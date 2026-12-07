"""C05 alternative, disposable in-memory synthetic experiment only.
Not installed in the bridge by default; not an approved database migration.
"""
from pathlib import Path
from contextlib import contextmanager
import json
from ledger_bridge import Actor,require_role,now,uid,append_audit,check_audit,one
from bridge_semantics import require,exact_int,canonical,digest,valid_date
SQL=Path(__file__).resolve().parent/'settlement_delta.sql'

def install_on_disposable_fixture(db):
    require(not db.in_transaction,'install requires no transaction')
    require(db.execute('PRAGMA database_list').fetchone()[2]=='','candidate restricted to in-memory fixture')
    require(db.execute('SELECT db_mode FROM db_metadata').fetchone()[0]=='SYNTHETIC_ISOLATED','synthetic only')
    require(db.execute('SELECT count(*) FROM return_receipts').fetchone()[0]==0,'legacy receipt reconciliation required')
    db.executescript('BEGIN IMMEDIATE;\n'+SQL.read_text()+'\nCOMMIT;')

@contextmanager
def tx(db):
    require(db.execute('PRAGMA database_list').fetchone()[2]=='' and not db.in_transaction,'candidate fixture required')
    require(db.execute('SELECT db_mode FROM db_metadata').fetchone()[0]=='SYNTHETIC_ISOLATED','synthetic only')
    require(db.execute('PRAGMA foreign_keys').fetchone()[0]==1 and db.execute('PRAGMA recursive_triggers').fetchone()[0]==1,'database guards required')
    db.execute('BEGIN IMMEDIATE')
    try:yield;db.commit()
    except BaseException:db.rollback();raise

def replay(db,actor,op,key,payload):
    require_role(actor);require(isinstance(key,str) and 0<len(key)<=128,'key required')
    fp=digest(payload);row=db.execute('SELECT * FROM idempotency_records WHERE client_id=? AND operation_name=? AND idempotency_key=?',(actor.actor_id,op,key)).fetchone()
    if row:
        require(row['payload_sha256']==fp,'idempotency mismatch');return fp,json.loads(row['response_body_json'])
    return fp,None

def finish(db,actor,bank,op,key,fp,entity,result,revision):
    require(db.execute('UPDATE seed_banks SET global_revision=? WHERE seed_bank_id=? AND global_revision=?',(revision+1,bank,revision)).rowcount==1,'stale revision')
    result=dict(result,revision=revision+1,mode='SYNTHETIC_C05_CANDIDATE')
    check_audit(db,bank);append_audit(db,bank,actor,op,entity,revision,revision+1,result,entity_type='return_intake')
    db.execute('INSERT INTO idempotency_records VALUES(?,?,?,?,?,?,?)',(actor.actor_id,op,key,fp,200,canonical(result),now()))
    require(not db.execute('PRAGMA foreign_key_check').fetchall(),'foreign key failure');return result

def record_intake(db,actor,loan_id,grams,expected_revision,key,reason,*,fault_hook=None):
    exact_int(grams,'receipt grams',1);exact_int(expected_revision,'revision');require(isinstance(reason,str) and 3<=len(reason.strip())<=500,'reason required')
    op='C05_INTAKE_LAB'; payload=dict(loanId=loan_id,grams=grams,revision=expected_revision,reason=reason,role=actor.role)
    with tx(db):
        fp,old=replay(db,actor,op,key,payload)
        if old is not None:return old
        loan=one(db.execute('SELECT * FROM loan_issues WHERE loan_id=?',(loan_id,)).fetchall(),'loan');bank=loan['seed_bank_id']
        b=one(db.execute('SELECT * FROM seed_banks WHERE seed_bank_id=?',(bank,)).fetchall(),'bank');require(b['global_revision']==expected_revision,'stale revision')
        src=one(db.execute('SELECT * FROM seed_lots WHERE lot_id=?',(loan['lot_id'],)).fetchall(),'source lot')
        day=valid_date(db.execute('SELECT vg_as_of()').fetchone()[0]);require(day>=loan['issue_date_local'],'receipt precedes issue')
        intake,lot,movement=uid(),uid(),uid();stamp=now()
        db.execute('INSERT INTO seed_lots VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(lot,bank,src['variety_id'],'RETURN-'+lot,day,None,'LOAN_RETURN_RECEIPT','UNTESTED','QUARANTINED','SYNTHETIC_FIXTURE',0,stamp))
        db.execute('INSERT INTO stock_movements VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(movement,bank,lot,None,'LOAN_RETURN_RECEIPT',grams,intake,1,None,actor.actor_id,day,reason,'SYNTHETIC_FIXTURE',stamp))
        if fault_hook:fault_hook('after_physical_receipt')
        db.execute('INSERT INTO lab_return_intakes VALUES(?,?,?,?,?,?,?,?,?)',(intake,bank,loan_id,lot,movement,grams,day,actor.actor_id,stamp))
        return finish(db,actor,bank,op,key,fp,intake,{'intakeId':intake,'lotId':lot,'receivedGrams':grams,'creditedGrams':0,'pendingGrams':grams},expected_revision)

def resolve_intake(db,actor,intake_id,test_id,disposition,expected_revision,key,reason,*,fault_hook=None):
    require(disposition in ('ACCEPTED','REJECTED'),'disposition required');exact_int(expected_revision,'revision');require(isinstance(reason,str) and 3<=len(reason.strip())<=500,'reason required')
    op='C05_DECISION_LAB';payload=dict(intakeId=intake_id,testId=test_id,disposition=disposition,revision=expected_revision,reason=reason,role=actor.role)
    with tx(db):
        fp,old=replay(db,actor,op,key,payload)
        if old is not None:return old
        intake=one(db.execute('SELECT * FROM lab_return_intakes WHERE intake_id=?',(intake_id,)).fetchall(),'intake');bank=intake['seed_bank_id']
        require(db.execute('SELECT global_revision FROM seed_banks WHERE seed_bank_id=?',(bank,)).fetchone()[0]==expected_revision,'stale revision')
        require(not db.execute('SELECT 1 FROM lab_return_decisions WHERE intake_id=?',(intake_id,)).fetchone(),'already resolved')
        bal=one(db.execute('SELECT * FROM lab_loan_balances WHERE loan_id=?',(intake['loan_id'],)).fetchall(),'loan balance');require(bal['outstanding_grams']>=0,'negative debt')
        received=intake['received_grams'];accepted=received if disposition=='ACCEPTED' else 0;credited=min(accepted,bal['outstanding_grams']);excess=accepted-credited;rejected=received-accepted
        day=valid_date(db.execute('SELECT vg_as_of()').fetchone()[0]);decision=uid()
        db.execute('INSERT INTO lab_return_decisions VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(decision,intake_id,test_id,disposition,accepted,credited,excess,rejected,day,actor.actor_id,reason,now()))
        if fault_hook:fault_hook('after_credit')
        remaining=bal['outstanding_grams']-credited
        if credited:
            db.execute('UPDATE loan_issues SET loan_status=? WHERE loan_id=?',('SETTLED' if remaining==0 else 'PARTIALLY_SETTLED',intake['loan_id']))
        return finish(db,actor,bank,op,key,fp,intake_id,{'decisionId':decision,'intakeId':intake_id,'acceptedGrams':accepted,'creditedGrams':credited,'excessGrams':excess,'rejectedGrams':rejected,'outstandingGrams':remaining,'eligibleReleaseGrams':0},expected_revision)
