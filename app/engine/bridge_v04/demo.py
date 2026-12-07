"""Synthetic-only end-to-end trace, using the original ledger and engine."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/'tests'))
from fixtures import fixture,BANK,SEASON,VAR,DUE,scenario
from ledger_bridge import Actor,draft_allocation,apply_allocation,reserve_preview,simulation_preview,conservation_preview,check_audit

def main():
    db=fixture();actor=Actor('fixture-coord','coordinator')
    def balances():
        return {'physicalGrams':db.execute('SELECT sum(delta_grams) FROM stock_movements').fetchone()[0], 'eligibleUnreservedGrams':db.execute('SELECT sum(eligible_unreserved_grams) FROM v_lot_physical_balances').fetchone()[0], 'loans':db.execute('SELECT count(*) FROM loan_issues').fetchone()[0], 'contractualDueGrams':db.execute('SELECT coalesce(sum(contractual_due_grams),0) FROM loan_issues').fetchone()[0], 'revision':db.execute('SELECT global_revision FROM seed_banks').fetchone()[0]}
    try:
        initial=balances();reserve=reserve_preview(db,BANK,SEASON,VAR);sim=simulation_preview(db,BANK,SEASON,VAR,scenario=scenario(),opening_receipts_in_transit=False)
        conservation=conservation_preview(db,BANK,SEASON,sources={VAR:{'sourceLotId':'lot-1','windowDaysRemaining':10}},net_plot_slots=2)
        draft=draft_allocation(db,actor,BANK,SEASON,VAR,DUE);after_draft=balances()
        outcome=apply_allocation(db,actor,draft['proposalId'],0,'demo-approve','Synthetic demo approval');final=balances()
        replay=apply_allocation(db,actor,draft['proposalId'],0,'demo-approve','Synthetic demo approval')
        if initial!=after_draft or outcome!=replay or balances()!=final or final!={'physicalGrams':4000,'eligibleUnreservedGrams':2000,'loans':3,'contractualDueGrams':12000,'revision':1}:raise RuntimeError('demo invariant failed')
        print(json.dumps({'scope':'synthetic-only; actual reference-engine and ledger calls','initial':initial,'reservePreview':reserve['result'],'simulationPreview':sim['result'],'conservationPreview':conservation['result'],'allocationDraft':draft['result'],'afterDraft':after_draft,'applied':outcome,'final':final,'replayIdentical':True,'auditChainHead':check_audit(db,BANK)},indent=2,ensure_ascii=False))
    finally:db.close()
if __name__=='__main__':main()
