"""Synthetic-only independent HTTP checks. Uses real allocation to create loans, never conditional skips."""
import json,sqlite3,sys,tempfile
from pathlib import Path
from contextlib import closing,contextmanager
from recovery_oracle import capture,digest
root=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(root))
from backend.app import create_app
from fastapi.testclient import TestClient
rows=[]
def record(id, condition, **obs):
    rows.append(dict(id=id,status='PASS' if condition else 'FAIL',observations=obs))
    assert condition, (id,obs)
def scalar(p,sql,args=()):
    with closing(sqlite3.connect(p)) as c:return c.execute(sql,args).fetchone()[0]
def fp(p): return digest(capture(p))
@contextmanager
def fixture(profile='default'):
    with tempfile.TemporaryDirectory(prefix='vg088_qa_') as td:
        p=Path(td)/'vg.sqlite3'; a=create_app(db_path=p,seed_synthetic=True,allow_testserver=True,decision_date='2026-12-03',coordinator_credential='qa-coord',admin_credential='qa-admin-123',demo_profile=profile)
        with TestClient(a) as c:
            ex=c.post('/v1/auth/exchange',json={'launcherToken':a.state.vg['security'].launcher_token});assert ex.status_code==200
            h={'X-VG-CSRF':ex.json()['csrfToken']};assert c.post('/v1/auth/unlock',headers=h,json={'role':'administrator','credential':'qa-admin-123'}).status_code==200
            yield p,c,h

def m1():
    scenario={'scenarioVersion':'LAB-DEVELOPMENT-ONLY','randomSeed':319,'numPaths':60,'targetHalfWidth':.2,'horizonSeasons':2,'returnLagSeasons':1,'harvestPerWithdrawnGram':2,'exogenousShockSpec':{'modelVersion':'IID_SHARED_STATE_V1','states':[{'stateId':'base','probability':1,'requestedGrams':6000,'lossFraction':0,'returnFraction':1,'acceptedFraction':1,'delaySeasons':0}]}}
    with fixture() as (p,c,h):
        before=fp(p); r=c.post('/v1/planning/simulation/preview',headers=h,json={'seasonId':'sea-1','varietyId':'var-1','openingReceiptsInTransit':False,'scenario':scenario});record('M1-01',r.status_code==422 and r.json()['detail']['errorCode']=='SIMULATION_REJECTED' and fp(p)==before,http=r.status_code,detail=r.json()['detail']['message'])
        v=c.post('/v1/varieties',headers=h,json={'varietyId':'var-e2e-01','varietyCode':'E2E-V1','cropType':'PADDY','nameEn':'Synthetic bulk','nameTa':'மாதிரி நெல்','enforceWholePackets':False,'packetGramsNum':None,'packetGramsDen':None});assert v.status_code==201,v.text
        r=c.post('/v1/receipts',headers=h,json={'varietyId':'var-e2e-01','lotCode':'LOT-E2E-QA','grams':2000,'intakeDateLocal':'2026-12-03'});assert r.status_code==201,r.text
        q=c.post('/v1/tests',headers=h,json={'lotId':r.json()['lotId'],'testDateLocal':'2026-12-03','testMethod':'RAG_DOLL_CLOTH','testedSeedCount':100,'germinatedSeedCount':90,'destructiveSampleGrams':50});assert q.status_code==201,q.text
        before=fp(p);r=c.post('/v1/planning/simulation/preview',headers=h,json={'seasonId':'sea-1','varietyId':'var-e2e-01','openingReceiptsInTransit':False,'scenario':scenario});record('M1-02',r.status_code==422 and r.json()['detail']['errorCode']=='SIMULATION_REJECTED' and 'quality/conservation policy' in r.json()['detail']['message'] and fp(p)==before,http=r.status_code,detail=r.json()['detail']['message'])
    with fixture('m1-nonpacket-demo') as (p,c,h):
        before=fp(p);r=c.post('/v1/planning/simulation/preview',headers=h,json={'seasonId':'sea-1','varietyId':'var-1','openingReceiptsInTransit':False,'scenario':scenario});assert r.status_code==200,r.text
        x=r.json();a=x['result'];ss=a['perSeasonStats'];record('M1-03',a['status']=='COMPLETED' and a['numPathsCompleted']==60 and a['numPathsFailed']==0 and a['randomSeed']==319 and a['horizonAnyShortageProb']==0 and ss[0]['expectedUnfulfilledGrams']==0 and ss[0]['expectedClosingPhysicalGrams']==4000 and ss[1]['expectedActualReturnGrams']==12000 and ss[1]['expectedClosingPhysicalGrams']==10000 and fp(p)==before,http=r.status_code,paths=a['numPathsCompleted'],closing=[ss[0]['expectedClosingPhysicalGrams'],ss[1]['expectedClosingPhysicalGrams']],returns=ss[1]['expectedActualReturnGrams'],unchanged=True)

def c05(partial):
    prefix='C05-P' if partial else 'C05-F'
    with fixture() as (p,c,h):
        assert scalar(p,'select count(*) from loan_issues')==0
        snap=c.get('/v1/snapshot').json();r=c.post('/v1/planning/allocation/draft',json={},headers=h);assert r.status_code==201,r.text
        r=c.post('/v1/planning/allocation/'+r.json()['proposalId']+'/approve',headers={**h,'Idempotency-Key':'qa-prov-initial'},json={'expectedRevision':snap['bank']['global_revision']});assert r.status_code==200,r.text
        loans=c.get('/v1/loans').json()['loans'];record(prefix+'-01',len(loans)==3 and sum(x['issued_grams'] for x in loans)==6000,loans=len(loans),issued=sum(x['issued_grams'] for x in loans));loan=loans[0]
        before=fp(p);r=c.post('/v1/returns',headers=h,json={'loanId':loan['loan_id'],'returnedGrams':500});record(prefix+'-02',r.status_code==422 and r.json()['detail']['errorCode']=='UNAPPROVED_POLICY_C05' and fp(p)==before,http=r.status_code)
        due=loan['contractual_due_grams'];received=due+1000 if partial else due;accepted=due+500 if partial else due;rejected=received-accepted;exp={**h,'X-VG-EXPERIMENTAL-POLICY':'C05-SYNTHETIC-ONLY'}
        r=c.post('/v1/experimental/c05/intake',json={'loanId':loan['loan_id'],'receivedGrams':received,'intakeDateLocal':'2026-12-03','reason':'Synthetic provenance control'},headers={**exp,'Idempotency-Key':'qa-prov-in'});assert r.status_code==201,r.text;intake=r.json();lot=intake['incomingLotId'];record(prefix+'-03',intake['creditedGrams']==0 and intake['pendingGrams']==received,received=received,pending=intake['pendingGrams'])
        r=c.post('/v1/tests',headers={**h,'Idempotency-Key':'qa-prov-quality'},json={'lotId':lot,'testDateLocal':'2026-12-03','testMethod':'RAG_DOLL_CLOTH','testedSeedCount':100,'germinatedSeedCount':90,'destructiveSampleGrams':0});assert r.status_code==201,r.text
        r=c.post(f"/v1/experimental/c05/intakes/{intake['intakeId']}/resolve",headers={**exp,'Idempotency-Key':'qa-prov-resolve'},json={'acceptedGrams':accepted,'rejectedGrams':rejected,'reason':'Synthetic quality settlement'});assert r.status_code==200,r.text;res=r.json()
        record(prefix+'-04',res['intakeStatus']==('ACCEPTED_PARTIAL' if partial else 'ACCEPTED_FULL') and res['creditedToContractGrams']==due and res['excessAcceptedGrams']==accepted-due and res['outstandingObligationGrams']==0,accepted=accepted,rejected=rejected,credited=res['creditedToContractGrams'],receipt=res['returnReceiptId'])
        before=fp(p);a=c.get('/v1/audit/verify').json();verified=a['verifiedLinkedReclassifications'];unexplained=a['unexplainedHistoricalReversals'];record(prefix+'-05',len(verified)==1 and len(unexplained)==0 and verified[0]['provenanceClass']=='VERIFIED_EXPERIMENTAL_LINKED_RECLASSIFICATION' and verified[0]['authoritativeOrdinarySettlement'] is False and verified[0]['deltaGrams']==-received and fp(p)==before,verified=verified,unexplained=unexplained,read_only=True)
        # Actual improper historical stock-only reversal, deliberately only in disposable baseline with restriction OFF.
        with closing(sqlite3.connect(p)) as db:
            m=db.execute("select movement_id,lot_id,season_id from stock_movements where event_kind='LOAN_ISSUE' and source_event_id=?",(loan['loan_id'],)).fetchone();assert m
            loan_before=db.execute('select * from loan_issues where loan_id=?',(loan['loan_id'],)).fetchone()
        r=c.post('/v1/adjustments',headers={**h,'Idempotency-Key':'qa-prov-improper'},json={'seasonId':m[2],'lotId':m[1],'eventKind':'REVERSAL_CORRECTION','deltaGrams':100,'reasonText':'Synthetic improper history control','counterEntryMovementId':m[0]});assert r.status_code==201,r.text;mid=r.json()['movementId'];
        with closing(sqlite3.connect(p)) as db: loan_after=db.execute('select * from loan_issues where loan_id=?',(loan['loan_id'],)).fetchone()
        before=fp(p);a=c.get('/v1/audit/verify').json();verified=a['verifiedLinkedReclassifications'];unexplained=a['unexplainedHistoricalReversals'];record(prefix+'-06',len(verified)==1 and len(unexplained)==1 and unexplained[0]['reversalMovementId']==mid and unexplained[0]['targetEventKind']=='LOAN_ISSUE' and unexplained[0]['provenanceClass']=='UNEXPLAINED_STOCK_ONLY_REVERSAL' and loan_before==loan_after and fp(p)==before and a['consistencyScope']=='STOCK_LEDGER_AND_AUDIT_CHAIN_ONLY_NOT_COMPLETE_CROSS_LEDGER',verified=verified,unexplained=unexplained,loan_preserved=loan_before==loan_after,stock_consistent=a['consistent'],read_only=True)
def run_all():
    rows.clear()
    m1(); c05(False); c05(True)
    assert len(rows)==15 and all(r['status']=='PASS' for r in rows)
    return rows

if __name__=='__main__':
    print(json.dumps(run_all(),indent=2))
