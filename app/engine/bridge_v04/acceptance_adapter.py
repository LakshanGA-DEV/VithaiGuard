"""Map nine original unchanged IA journeys to the synthetic bridge, not production.
Unsupported journeys are blocked by the subset runner, never given canned results.
"""
import sys,json,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent;sys.path.insert(0,str(ROOT/'tests'))
from fixtures import fixture,BANK,SEASON,VAR,DUE,AS_OF
from ledger_bridge import open_db,draft_allocation,apply_allocation,Actor,StaleProposal,ContractError
SUPPORTED={'IA-01','IA-02','IA-03','IA-04','IA-05','IA-06','IA-09','IA-10','IA-11'}
class InjectedFailure(RuntimeError):pass

def observation(db):
    return {'revision':db.execute('SELECT global_revision FROM seed_banks WHERE seed_bank_id=?',(BANK,)).fetchone()[0],
      'physical_g':db.execute('SELECT coalesce(sum(delta_grams),0) FROM stock_movements WHERE seed_bank_id=?',(BANK,)).fetchone()[0],
      'eligible_g':db.execute('SELECT coalesce(sum(eligible_unreserved_grams),0) FROM v_lot_physical_balances WHERE seed_bank_id=?',(BANK,)).fetchone()[0],
      'issued_g':db.execute("SELECT -coalesce(sum(delta_grams),0) FROM stock_movements WHERE seed_bank_id=? AND event_kind='LOAN_ISSUE'",(BANK,)).fetchone()[0],
      'received_g':db.execute("SELECT coalesce(sum(delta_grams),0) FROM stock_movements WHERE seed_bank_id=? AND event_kind='LOAN_RETURN_RECEIPT'",(BANK,)).fetchone()[0],
      'contractual_outstanding_g':db.execute('SELECT coalesce(sum(contractual_due_grams-waived_grams),0) FROM loan_issues WHERE seed_bank_id=?',(BANK,)).fetchone()[0]-db.execute('SELECT coalesce(sum(applied_to_contract_grams),0) FROM return_receipts WHERE seed_bank_id=?',(BANK,)).fetchone()[0]}

def run(req):
    if req['protocol']!='vg-acceptance/0.1' or req['case_id'] not in SUPPORTED:raise ValueError('unsupported lab journey')
    setup=req['setup'];obs=[];drafts={};coord=Actor('fixture-coord','coordinator')
    if setup['packet_g']!=1000:raise ValueError('unsupported fixture packet size')
    with tempfile.TemporaryDirectory() as temp:
        path=Path(temp)/'fixture.sqlite';db=fixture(path,packet=True,reserve=setup['reserve_g'],second_lot=False,opening_g=setup['opening_g'],held_g=0,opening_passed=setup.get('opening_condition')!='QUARANTINED',requests=setup['requests'],multiplier=setup['return_multiplier'])
        if setup.get('opening_condition')=='QUARANTINED':db.execute("UPDATE seed_lots SET distribution_eligibility='QUARANTINED'")
        try:
            for step in req['steps']:
                action=step['action'];args=step['args'];o={}
                if action=='propose':
                    p=draft_allocation(db,coord,BANK,SEASON,VAR,DUE);drafts[args['draft']]=p;r=p['result']
                    o.update(outcome='INFEASIBLE' if r['status']=='INFEASIBLE' else 'RESERVE_DEFICIT' if r['preExistingReserveDeficitGrams'] else 'OK',allocations={x['requestId']:x['recommendedGrams'] for x in r['lines'] if x['recommendedGrams']},equity=r['metrics']['minFulfillmentRatio'],deficit_g=r['preExistingReserveDeficitGrams'],raw={'status':r['status'],'warningCodes':r['warningCodes'],'reasonCodes':r['reasonCodes'],'proposalId':p['proposalId']})
                elif action=='apply':
                    actor=Actor('fixture-coord' if args['role']=='coordinator' else 'fixture-view',args['role']);p=drafts.get(args['draft']);pid=p['proposalId'] if p else args['draft'];key=args['key']
                    prior=db.execute('SELECT response_body_json FROM idempotency_records WHERE client_id=? AND operation_name=? AND idempotency_key=?',(actor.actor_id,'APPLY_ALLOCATION_LAB',key)).fetchone()
                    def fault(stage):
                        if stage=='after_movement' and args.get('inject_failure')=='mid_transaction':raise InjectedFailure(stage)
                    try:
                        a=apply_allocation(db,actor,pid,args['expected_revision'],key,'Fixture approval',fault_hook=fault)
                        o.update(outcome='REPLAY' if prior and json.loads(prior[0])==a else 'OK',raw=a)
                        if p:o['allocations']={x['requestId']:x['recommendedGrams'] for x in p['result']['lines'] if x['recommendedGrams']}
                    except StaleProposal as e:o.update(outcome='STALE',raw={'error':str(e)})
                    except InjectedFailure as e:o.update(outcome='ROLLED_BACK',raw={'error':str(e)})
                    except ContractError as e:
                        text=str(e);status='FORBIDDEN' if 'permission' in text else 'CONFLICT' if 'idempotency key reused' in text else 'REJECTED';o.update(outcome=status,raw={'error':text})
                elif action=='restart':db.close();db=open_db(path,AS_OF);o.update(outcome='OK',raw={'integrityCheck':db.execute('PRAGMA integrity_check').fetchone()[0]})
                elif action=='snapshot':o.update(outcome='OK')
                else:raise ValueError('unsupported action '+action)
                o['state']=observation(db);obs.append(o)
        finally:db.close()
    return {'protocol':'vg-acceptance/0.1','case_id':req['case_id'],'observations':obs}
if __name__=='__main__':print(json.dumps(run(json.load(sys.stdin)),ensure_ascii=False,allow_nan=False))
