"""Synthetic-only isolated integration proof, not an HTTP service or production authorization.
Original Neon 0.2.1 DDL and Astra 1.0.0-review code are preserved unchanged.
"""
from pathlib import Path
from datetime import date, datetime, timezone
from contextlib import contextmanager
from dataclasses import dataclass
from uuid import uuid4
from fractions import Fraction
import json, sqlite3, hashlib
from bridge_semantics import canonical,digest,require,ContractError,valid_date,exact_int
from engine_boundary import execute,validate_input,validate_output
ROOT=Path(__file__).resolve().parent
DDL=ROOT/'upstream/neon/PROVISIONAL_DATABASE_SCHEMA.sql'
VERSION='1.0.0-review'
BANK_TABLES=('bank_policies','seed_varieties','agricultural_seasons','seed_lots','quality_tests','stock_movements','reserve_policies','conservation_criteria','regeneration_reservations','seed_requests','loan_issues','return_receipts')
class StaleProposal(ContractError): pass
@dataclass(frozen=True)
class Actor:
    actor_id: str
    role: str

def now():return datetime.now(timezone.utc).isoformat()
def uid():return str(uuid4())
def open_db(path,as_of,*,initialize=False):
    """Lab-only clock: supplied by test fixture, not an HTTP/client clock."""
    valid_date(as_of)
    db=sqlite3.connect(path,isolation_level=None,timeout=5);db.row_factory=sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON');db.execute('PRAGMA recursive_triggers=ON');db.execute('PRAGMA busy_timeout=5000');db.execute('PRAGMA synchronous=FULL')
    db.create_function('vg_as_of',0,lambda:as_of)
    try:
        if initialize:
            require(not db.execute("SELECT 1 FROM sqlite_master WHERE type='table'").fetchone(),'initialization requires empty database')
            db.executescript(DDL.read_text());db.execute("INSERT INTO db_metadata VALUES(1,'0.2.1-provisional','SYNTHETIC_ISOLATED',?,'Asia/Kolkata')",(now(),))
        verify_mode(db)
        return db
    except BaseException:
        db.close();raise

def verify_mode(db):
    meta=db.execute('SELECT * FROM db_metadata').fetchall()
    require(len(meta)==1 and meta[0]['db_mode']=='SYNTHETIC_ISOLATED' and meta[0]['schema_version']=='0.2.1-provisional','only isolated synthetic v0.2.1 database accepted')
    require(db.execute('PRAGMA foreign_keys').fetchone()[0]==1 and db.execute('PRAGMA recursive_triggers').fetchone()[0]==1,'database protection disabled')
    require(not db.execute("SELECT 1 FROM sqlite_master WHERE name='lab_return_intakes'").fetchone(),'C05 candidate database cannot use baseline bridge')

@contextmanager
def transaction(db,write=False):
    require(not db.in_transaction,'nested or external transaction unsupported')
    db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
    try:
        verify_mode(db);yield;db.commit()
    except BaseException:
        db.rollback();raise

def one(rows,label):
    require(len(rows)==1,f'{label}: exactly one row required');return dict(rows[0])

def bank_state(db,bank):
    b=one(db.execute('SELECT * FROM seed_banks WHERE seed_bank_id=? AND is_archived=0',(bank,)).fetchall(),'bank')
    state={'bank':b,'decisionDate':db.execute('SELECT vg_as_of()').fetchone()[0]}
    valid_date(state['decisionDate'])
    for table in BANK_TABLES:
        # fixed table names, bounded row retrieval; sort by canonical bytes to avoid row-order sensitivity.
        rows=db.execute(f'SELECT * FROM {table} WHERE seed_bank_id=?',(bank,)).fetchmany(20001)
        require(len(rows)<=20000,f'lab row limit: {table}')
        state[table]=sorted((dict(x) for x in rows),key=canonical)
    require(not any(valid_date(x['event_date_local'])>state['decisionDate'] for x in state['stock_movements']),'future ledger movement / historical replay unsupported')
    return state

def byid(rows,key,value):return one([x for x in rows if x[key]==value],key)

def context(state,season,variety):
    a=state['decisionDate']; b=state['bank']; s=byid(state['agricultural_seasons'],'season_id',season)
    require(s['season_status']=='ACTIVE' and valid_date(s['local_start_date'])<=a<=valid_date(s['local_end_date']),'decision date outside active season')
    v=byid(state['seed_varieties'],'variety_id',variety);require(not v['is_archived'],'archived variety')
    c=one([x for x in state['conservation_criteria'] if x['variety_id']==variety and x['is_active']],'active quality/conservation policy')
    r=one([x for x in state['reserve_policies'] if x['variety_id']==variety and x['season_id']==season and x['is_active']],'active reserve policy')
    require(r['policy_mode']=='FIXED_GRAMS','unsupported reserve policy')
    p=one([x for x in state['bank_policies'] if x['is_active'] and valid_date(x['effective_from_date'])<=a],'effective bank policy')
    require(p['tie_break_rule'] in ('RECEIVED_ORDER','STABLE_GROUP_ID'),'unsupported tie rule')
    return s,v,c,r,p

def lot_projection(state,variety,criteria,db):
    a=state['decisionDate']; lots=[];gross=held=committed=0;review=[]
    for lot in state['seed_lots']:
        if lot['variety_id']!=variety:continue
        k=lot['lot_id'];mass=sum(x['delta_grams'] for x in state['stock_movements'] if x['lot_id']==k)
        exact_int(mass,'physical balance');com=sum(x['reserved_grams'] for x in state['regeneration_reservations'] if x['source_lot_id']==k and x['reservation_status']=='COMMITTED')
        exact_int(com,'commitments');committed+=com
        require(lot['measurement_provenance']=='SYNTHETIC_FIXTURE','non-synthetic lot in lab')
        intake=valid_date(lot['intake_date_local']); expiry=lot['expiry_date_local'];require(intake<=a,'future lot not supported')
        ts=sorted([x for x in state['quality_tests'] if x['lot_id']==k and intake<=valid_date(x['test_date_local'])<=a],key=lambda x:(x['test_date_local'],x['created_at_utc'],x['test_id']))
        t=ts[-1] if ts else None
        passq=bool(not lot['is_archived'] and lot['distribution_eligibility']=='ELIGIBLE' and lot['quality_test_status']=='PASSED' and (expiry is None or valid_date(expiry)>a) and t and t['verdict']=='PASSED' and t['germination_ratio']>=criteria['min_germination_ratio'] and 0<=(date.fromisoformat(a)-date.fromisoformat(t['test_date_local'])).days<=criteria['max_test_age_days'])
        net=max(0,mass-com) if passq else 0
        if passq:gross+=mass
        else:held+=mass
        if com>(mass if passq else 0):review.append(k)
        view=db.execute('SELECT eligible_unreserved_grams FROM v_lot_physical_balances WHERE lot_id=?',(k,)).fetchone()
        require((view[0] if view else 0)==net,'SQL view disagrees with independent dated eligibility projection')
        lots.append({'lotId':k,'eligibleUnreservedGrams':net,'expiryDateLocal':expiry,'qualityCurrentPassed':passq})
    return lots,gross,held,committed,review

def project_allocation(db,bank,season,variety,due_season,objective='MAX_MIN'):
    state=bank_state(db,bank);s,v,c,r,p=context(state,season,variety);a=state['decisionDate']
    due=byid(state['agricultural_seasons'],'season_id',due_season)
    require(due['season_order']>s['season_order'] and valid_date(due['default_return_due_date'])>a,'invalid future due season')
    lots,gross,held,committed,review=lot_projection(state,variety,c,db)
    require(not review,'existing commitment deficit or held commitment requires coordinator review')
    require(sum(x['eligibleUnreservedGrams'] for x in lots)==gross-committed,'net commitment mismatch')
    rows=[]
    for req in state['seed_requests']:
        if req['season_id']!=season or req['variety_id']!=variety:continue
        if req['request_status'] not in ('OPEN','FULFILLED_PARTIAL'):continue
        issued=sum(x['issued_grams'] for x in state['loan_issues'] if x['request_id']==req['request_id'])
        # No silently reset fairness/minimum semantics for already partly served requests.
        require(issued==0 and req['request_status']=='OPEN','partial-request continuation policy not approved')
        require(valid_date(req['request_date_local'])<=a,'future request')
        rows.append({'requestId':req['request_id'],'anonymousGroupCode':req['anonymous_group_code'],'receivedOrder':req['received_order'],'requestedGrams':req['requested_grams'],'approvedMinGrams':req['approved_min_grams']})
    variety_dto={'varietyId':variety,'enforceWholePackets':bool(v['enforce_whole_packets'])}
    if v['packet_grams_num'] is not None:variety_dto.update(packetGramsNum=v['packet_grams_num'],packetGramsDen=v['packet_grams_den'])
    d={'contractVersion':VERSION,'seedBankId':bank,'seasonId':season,'snapshotRevision':state['bank']['global_revision'],'variety':variety_dto,'eligibleLots':lots,'reservePolicy':{'policyVersion':r['policy_version'],'policyMode':'FIXED_GRAMS','reserveGrams':r['reserve_grams']},'tieBreakRule':p['tie_break_rule'],'requests':rows,'asOfDate':a,'allocationObjective':objective}
    binding={'bankStateDigest':digest(state),'dueSeasonId':due_season,'dueDate':due['default_return_due_date'],'repaymentNum':p['default_repayment_multiplier_num'],'repaymentDen':p['default_repayment_multiplier_den'],'bankPolicyId':p['policy_id'],'criteriaId':c['criteria_id'],'reservePolicyId':r['reserve_policy_id'],'dbMode':'SYNTHETIC_ISOLATED'}
    return d,binding

def require_role(actor):
    require(isinstance(actor,Actor) and actor.role in ('coordinator','administrator') and bool(actor.actor_id.strip()),'coordinator permission required')

def draft_allocation(db,actor,bank,season,variety,due_season,objective='MAX_MIN',timeout=12):
    require_role(actor)
    with transaction(db):d,binding=project_allocation(db,bank,season,variety,due_season,objective)
    result,manifest=execute('allocation',d,timeout)
    snapshot_id=uid();proposal_id=uid();stamp=now()
    envelope={'input':d,'binding':binding};meta={'manifest':manifest,'result':result,'snapshotEnvelopeDigest':digest(envelope),'experimental':True}
    with transaction(db,True):
        if digest(bank_state(db,bank))!=binding['bankStateDigest']:raise StaleProposal('snapshot changed during computation')
        current=project_allocation(db,bank,season,variety,due_season,objective)
        if current!=(d,binding):raise StaleProposal('snapshot changed during computation')
        db.execute('INSERT INTO operational_snapshots VALUES(?,?,?,?,?,?)',(snapshot_id,bank,d['snapshotRevision'],digest(d),canonical(envelope),stamp))
        db.execute('INSERT INTO proposals VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(proposal_id,bank,season,snapshot_id,d['snapshotRevision'],'ALLOCATION',VERSION,binding['reservePolicyId'],None,result['status'],'DRAFT',canonical(result['lines']),canonical(result['reasonCodes']),canonical(result['bindingConstraints']),canonical(meta),actor.actor_id,stamp))
    return {'proposalId':proposal_id,'snapshotId':snapshot_id,'result':result,'manifest':manifest}

def append_audit(db,bank,actor,action,entity,before,after,details,*,entity_type='proposal'):
    prev=db.execute('SELECT event_hash FROM audit_events WHERE seed_bank_id=? ORDER BY rowid DESC LIMIT 1',(bank,)).fetchone()
    prior=prev[0] if prev else '0'*64
    record={'audit_id':uid(),'seed_bank_id':bank,'event_timestamp_utc':now(),'actor_id':actor.actor_id,'actor_role':actor.role,'action_type':action,'entity_type':entity_type,'entity_id':entity,'before_revision':before,'after_revision':after,'details_json':canonical(details),'prev_event_hash':prior}
    hash_=digest(record)
    db.execute('INSERT INTO audit_events VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',tuple(record.values())+(hash_,))
    return hash_

def check_audit(db,bank):
    prior='0'*64
    for row in db.execute('SELECT * FROM audit_events WHERE seed_bank_id=? ORDER BY rowid',(bank,)):
        data=dict(row);hash_=data.pop('event_hash');require(data['prev_event_hash']==prior and digest(data)==hash_,'audit chain mismatch');prior=hash_
    return prior

def apply_allocation(db,actor,proposal_id,expected_revision,key,reason,*,fault_hook=None):
    """Synthetic test approval. Trusted Actor supplied by harness; no actual auth claimed."""
    require_role(actor);exact_int(expected_revision,'revision');require(isinstance(key,str) and 0<len(key)<=128,'invalid idempotency key');require(isinstance(reason,str) and 3<=len(reason.strip())<=500,'reason required')
    fingerprint=digest({'proposalId':proposal_id,'revision':expected_revision,'reason':reason,'role':actor.role})
    def fail(step):
        if fault_hook:fault_hook(step)
    with transaction(db,True):
        replay=db.execute('SELECT * FROM idempotency_records WHERE client_id=? AND operation_name=? AND idempotency_key=?',(actor.actor_id,'APPLY_ALLOCATION_LAB',key)).fetchone()
        if replay:
            require(replay['payload_sha256']==fingerprint,'idempotency key reused with different payload');return json.loads(replay['response_body_json'])
        p=one(db.execute('SELECT * FROM proposals WHERE proposal_id=?',(proposal_id,)).fetchall(),'proposal')
        require(p['proposal_status']=='DRAFT' and p['proposal_mode']=='ALLOCATION' and p['solver_status'] in ('OPTIMAL','FEASIBLE'),'non-actionable proposal')
        snap=one(db.execute('SELECT * FROM operational_snapshots WHERE snapshot_id=?',(p['snapshot_id'],)).fetchall(),'snapshot')
        envelope=json.loads(snap['payload_json']);d=envelope['input'];binding=envelope['binding'];meta=json.loads(p['assumptions_json']);result=meta['result'];m=meta['manifest']
        require(snap['input_digest_sha256']==digest(d) and meta['snapshotEnvelopeDigest']==digest(envelope) and m['inputDigestSha256']==digest(d) and m['outputDigestSha256']==digest(result),'proposal integrity mismatch')
        expected_engine=hashlib.sha256((ROOT/'upstream/astra/reference_engine/__init__.py').read_bytes()).hexdigest()
        require(m['engineSourceSha256']==expected_engine and p['method_version']==VERSION and p['policy_version_ref']==binding['reservePolicyId'],'engine/policy identity mismatch')
        require(p['snapshot_revision']==snap['snapshot_revision']==d['snapshotRevision']==expected_revision,'proposal revision mismatch')
        require(p['seed_bank_id']==snap['seed_bank_id']==d['seedBankId'] and p['season_id']==d['seasonId'],'proposal scope mismatch')
        require(p['solver_status']==result['status'] and json.loads(p['lines_json'])==result['lines'] and json.loads(p['reason_codes_json'])==result['reasonCodes'] and json.loads(p['binding_constraints_json'])==result['bindingConstraints'],'stored proposal fields disagree')
        bank=p['seed_bank_id']
        if digest(bank_state(db,bank))!=binding['bankStateDigest']:raise StaleProposal('inventory, policy, date or request changed; recompute')
        current=project_allocation(db,bank,p['season_id'],d['variety']['varietyId'],binding['dueSeasonId'],d['allocationObjective'])
        if current!=(d,binding):raise StaleProposal('inventory, policy, date or request changed; recompute')
        validate_input('allocation',d);validate_output('allocation',d,result)
        assignments=result['lotAssignments'];require(bool(assignments),'zero allocation requires no physical application')
        # Validate exact per-loan repayment before any write; splitting across lots may make terms fractional.
        terms=[];num=exact_int(binding['repaymentNum'],'repayment numerator',1);den=exact_int(binding['repaymentDen'],'repayment denominator',1);require(num>=den,'repayment below principal outside schema')
        for line in assignments:
            grams=line['assignedGrams'];owed,rem=divmod(grams*num,den)
            require(not rem and grams*num<=2**63-1,'fractional or overflowing per-lot debt');exact_int(owed,'debt');terms.append((line,owed))
        after=expected_revision+1;approval=uid();stamp=now();a=d['asOfDate'];season=d['seasonId']
        db.execute('INSERT INTO coordinator_approvals VALUES(?,?,?,?,?,?,?,?,?,?,?)',(approval,bank,proposal_id,expected_revision,after,'APPROVED_AS_IS',canonical(result['lines']),actor.actor_id,actor.role,reason,stamp));fail('after_approval')
        loan_ids=[]
        for line,owed in terms:
            loan=uid();move=uid();grams=line['assignedGrams']
            db.execute('INSERT INTO stock_movements VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(move,bank,line['lotId'],season,'LOAN_ISSUE',-grams,loan,1,None,actor.actor_id,a,reason,'SYNTHETIC_FIXTURE',stamp));fail('after_movement')
            db.execute('INSERT INTO loan_issues VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(loan,bank,season,line['requestId'],line['lotId'],proposal_id,approval,move,grams,num,den,owed,binding['dueSeasonId'],binding['dueDate'],a,'OPEN',0,None,stamp));loan_ids.append(loan);fail('after_loan')
        for line in result['lines']:
            g=line['recommendedGrams'];req=next(x for x in d['requests'] if x['requestId']==line['requestId'])
            status='FULFILLED_FULL' if g==req['requestedGrams'] else 'FULFILLED_PARTIAL' if g else 'DENIED_SHORTAGE'
            db.execute('UPDATE seed_requests SET request_status=? WHERE request_id=?',(status,line['requestId']))
        fail('after_requests')
        db.execute('UPDATE proposals SET proposal_status=? WHERE proposal_id=?',('APPROVED_APPLIED',proposal_id))
        require(db.execute('UPDATE seed_banks SET global_revision=? WHERE seed_bank_id=? AND global_revision=?',(after,bank,expected_revision)).rowcount==1,'revision race')
        check_audit(db,bank)
        response={'proposalId':proposal_id,'approvalId':approval,'loanIds':loan_ids,'issuedGrams':result['metrics']['totalRecommendedGrams'],'revision':after,'mode':'SYNTHETIC_ISOLATED'}
        append_audit(db,bank,actor,'APPLY_ALLOCATION_LAB',proposal_id,expected_revision,after,response);fail('after_audit')
        db.execute('INSERT INTO idempotency_records VALUES(?,?,?,?,?,?,?)',(actor.actor_id,'APPLY_ALLOCATION_LAB',key,fingerprint,200,canonical(response),stamp));fail('after_idempotency')
        require(not db.execute('PRAGMA foreign_key_check').fetchall(),'foreign key violation')
        return response

def check_readback(db,bank,state_digest):
    with transaction(db):
        if digest(bank_state(db,bank))!=state_digest:raise StaleProposal('read-only planning snapshot changed during computation')

def reserve_preview(db,bank,season,variety,timeout=12):
    with transaction(db):
        state=bank_state(db,bank);_,_,c,r,_=context(state,season,variety)
        lots,gross,held,committed,review=lot_projection(state,variety,c,db)
        d={'contractVersion':VERSION,'policyVersion':r['policy_version'],'eligibleMassGrams':gross,'committedGrams':committed,'reserveGrams':r['reserve_grams']}
        state_digest=digest(state)
    result,manifest=execute('reserve',d,timeout);check_readback(db,bank,state_digest)
    # Lot-bound commitments can be unusable even when aggregate arithmetic looks healthy.
    # Expose independently as adapter diagnostics, never invent a normative engine code.
    return {'input':d,'result':result,'manifest':manifest,'bankStateDigest':state_digest,'snapshotRevision':state['bank']['global_revision'],
            'adapterDiagnostics':{'heldPhysicalGrams':held,'lotCommitmentReviewIds':review,'distributionBlockedForReview':bool(review),'commitmentDeficitWithoutEngineWarning':result['commitmentDeficitGrams']>0 and not result['warningCodes']},'mode':'SYNTHETIC_ISOLATED'}

def simulation_preview(db,bank,season,variety,*,scenario,opening_receipts_in_transit,timeout=12):
    """Ledger-derived opening balances, explicitly supplied exogenous scenario.
    No guess at pending receipts or quality settlement; this is a narrow synthetic proof.
    """
    require(opening_receipts_in_transit is False,'opening transit must be explicitly known absent for this synthetic scenario')
    allowed={'scenarioVersion','randomSeed','numPaths','targetHalfWidth','horizonSeasons','returnLagSeasons','harvestPerWithdrawnGram','exogenousShockSpec'}
    require(set(scenario)==allowed,'scenario must contain only declared assumption fields')
    horizon=exact_int(scenario['horizonSeasons'],'horizon',1,10)
    with transaction(db):
        state=bank_state(db,bank);s,v,c,r,p=context(state,season,variety)
        require(not v['enforce_whole_packets'],'aggregate simulator does not model packet/lot fragmentation; unsupported ledger mode')
        lots,gross,held,committed,review=lot_projection(state,variety,c,db);require(not review,'opening commitments require review')
        seasons={x['season_id']:x['season_order'] for x in state['agricultural_seasons']}
        orders=set(seasons.values());require(all(s['season_order']+i in orders for i in range(horizon)),'planning horizon lacks explicit season records')
        lot_ids={x['lotId'] for x in lots}; loans=[x for x in state['loan_issues'] if x['lot_id'] in lot_ids]
        loan_ids={x['loan_id'] for x in loans}
        require(not any(x['loan_id'] in loan_ids for x in state['return_receipts']),'opening receipts require approved quality-settlement projection; not supported')
        cohorts=[]
        for loan in loans:
            remaining=loan['contractual_due_grams']-loan['waived_grams']
            require(remaining>=0,'invalid loan balance')
            if not remaining:continue
            require(loan['loan_status'] in ('OPEN','OVERDUE'),'ambiguous outstanding loan status')
            require(valid_date(loan['issue_date_local'])<=state['decisionDate'],'future loan')
            cohorts.append({'loanId':loan['loan_id'],'varietyId':variety,'outstandingGrams':remaining,'dueSeasonOffset':seasons[loan['due_season_id']]-s['season_order'],'issuedGrams':loan['issued_grams']})
        schedule=[0]*horizon
        for x in state['regeneration_reservations']:
            if x['variety_id']!=variety:continue
            require(x['reservation_status']!='WITHDRAWN_FOR_SOWING','opening scheduled harvest unsupported')
            if x['reservation_status']=='COMMITTED':
                offset=seasons[x['target_season_id']]-s['season_order'];require(offset>=0,'overdue regeneration commitment requires review')
                if offset<horizon:schedule[offset]+=x['reserved_grams']
        d=dict(scenario,contractVersion=VERSION,seedBankId=bank,varietyId=variety,snapshotRevision=state['bank']['global_revision'],openingEligibleMassGrams=gross,openingHeldGrams=held,openingCommittedGrams=committed,reserveGrams=r['reserve_grams'],reservePolicyVersion=r['policy_version'],issueMultiplierNum=p['default_repayment_multiplier_num'],issueMultiplierDen=p['default_repayment_multiplier_den'],regenWithdrawalSchedule=schedule,openLoanCohorts=cohorts)
        state_digest=digest(state)
    result,manifest=execute('simulation',d,timeout);check_readback(db,bank,state_digest)
    return {'input':d,'result':result,'manifest':manifest,'bankStateDigest':state_digest,'mode':'SYNTHETIC_ISOLATED','limitations':['Opening transit absence is a supplied synthetic scenario assumption, not independently observed.','One variety; exogenous IID scenario, fixed reserve, no external procurement, no quality transitions beyond accepted/held split.','Due offsets use explicitly assigned due season order; no independent calendar validation.','No physical writes or settlement effects.']}

def conservation_preview(db,bank,target_season,*,sources,net_plot_slots,timeout=12):
    """Caller supplies synthetic calendar and net resource assumptions, not raw eligible stock."""
    slots=exact_int(net_plot_slots,'net plot slots',0,10000)
    require(isinstance(sources,dict) and 0<len(sources)<=200,'source map required')
    with transaction(db):
        state=bank_state(db,bank);s=byid(state['agricultural_seasons'],'season_id',target_season)
        require(s['season_status'] in ('ACTIVE','PLANNED') and valid_date(s['local_end_date'])>=state['decisionDate'],'closed target season')
        candidates=[];policy_bindings={}
        for variety,assumption in sorted(sources.items()):
            require(set(assumption)=={'sourceLotId','windowDaysRemaining'},'explicit source and window required')
            days=exact_int(assumption['windowDaysRemaining'],'planting window days',0,3660)
            require(days>0,'zero-day planting convention not approved; blocked')
            v=byid(state['seed_varieties'],'variety_id',variety);require(not v['is_archived'],'archived variety')
            c=one([x for x in state['conservation_criteria'] if x['variety_id']==variety and x['is_active']],'active criteria')
            r=one([x for x in state['reserve_policies'] if x['variety_id']==variety and x['season_id']==target_season and x['is_active']],'target season reserve')
            require(r['policy_mode']=='FIXED_GRAMS','unsupported reserve')
            lots,gross,held,committed,review=lot_projection(state,variety,c,db);require(not review,'lot commitment review required')
            src=byid(lots,'lotId',assumption['sourceLotId']);lot=byid(state['seed_lots'],'lot_id',src['lotId'])
            ts=sorted([x for x in state['quality_tests'] if x['lot_id']==src['lotId'] and lot['intake_date_local']<=x['test_date_local']<=state['decisionDate']],key=lambda x:(x['test_date_local'],x['created_at_utc'],x['test_id']))
            q=ts[-1]['germination_ratio'] if ts else None
            status='PASSED' if src['qualityCurrentPassed'] else 'UNTESTED' if not ts else 'FAILED' if ts[-1]['verdict']!='PASSED' or q<c['min_germination_ratio'] else 'STALE'
            allowed=json.loads(c['allowed_season_types_json']);require(isinstance(allowed,list) and all(isinstance(x,str) for x in allowed),'invalid allowed season types')
            candidates.append({'varietyId':variety,'sourceLotId':src['lotId'],'sourceEligibleUnreservedGrams':src['eligibleUnreservedGrams'],'eligibleUnreservedGrams':gross-committed,'reserveGrams':r['reserve_grams'],'lowStockCutoffGrams':c['low_stock_cutoff_grams'],'minGerminationRatio':c['min_germination_ratio'],'latestGerminationRatio':q,'qualityTestStatus':status,'minRepresentativeSampleGrams':c['min_representative_sample_grams'],'allowedSeasonTypes':allowed,'hasVerifiedBackup':bool(c['has_verified_backup']),'localRarityClass':v['local_rarity_class'],'plotCostUnits':c['plot_cost_units'],'windowDaysRemaining':days})
            policy_bindings[variety]={'reservePolicyId':r['reserve_policy_id'],'reserveVersion':r['policy_version'],'criteriaId':c['criteria_id'],'criteriaVersion':c['criteria_version']}
        d={'contractVersion':VERSION,'seedBankId':bank,'snapshotRevision':state['bank']['global_revision'],'targetSeasonId':target_season,'targetSeasonType':s['season_type'],'availablePlotSlots':slots,'candidates':candidates};state_digest=digest(state)
    result,manifest=execute('conservation',d,timeout);check_readback(db,bank,state_digest)
    return {'input':d,'result':result,'manifest':manifest,'bankStateDigest':state_digest,'policyBindings':policy_bindings,'mode':'SYNTHETIC_ISOLATED','limitations':['Net plot slots and planting windows are supplied synthetic assumptions; no field verification.','Zero-day windows blocked pending policy.','Shortlist only: no reservation or physical withdrawal is applied.']}
