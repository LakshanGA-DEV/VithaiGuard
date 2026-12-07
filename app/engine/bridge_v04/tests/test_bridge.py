import sys, unittest, json, copy, tempfile, sqlite3, threading
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'upstream/astra'))
from ledger_bridge import *
from engine_boundary import execute,validate_input,validate_output,EngineTimeout,EngineRejected
from bridge_semantics import ContractError,digest
from reference_engine import evaluate
from jsonschema import ValidationError
from fixtures import *
COORD=Actor('fixture-coord','coordinator');VIEWER=Actor('fixture-view','viewer')
def draft(db,**kwargs):return draft_allocation(db,COORD,BANK,SEASON,VAR,DUE,**kwargs)
def apply(db,p,key='key-1',**kwargs):return apply_allocation(db,COORD,p['proposalId'],0,key,'Synthetic approval',**kwargs)
def count(db,table):return db.execute(f'SELECT count(*) FROM {table}').fetchone()[0]
def balance(db):return db.execute('SELECT SUM(delta_grams) FROM stock_movements').fetchone()[0]
def state(db):return [list(map(tuple,db.execute(f'SELECT * FROM {t} ORDER BY rowid'))) for t in ('seed_banks','seed_requests','stock_movements','loan_issues','proposals','operational_snapshots','coordinator_approvals','audit_events','idempotency_records')]
class BridgeTests(unittest.TestCase):
    def setUp(self):self.db=fixture()
    def tearDown(self):self.db.close()
    def test_01_projection_and_draft(self):
        p=draft(self.db);r=p['result'];self.assertEqual(r['metrics']['totalRecommendedGrams'],6000)
        self.assertEqual([x['recommendedGrams'] for x in r['lines']],[4000,2000]);self.assertEqual(balance(self.db),10000)
        self.assertEqual(r['eligibleMassGrams'],8000);self.assertIn('LOT_EXCLUDED',r['warningCodes']);self.assertEqual(count(self.db,'loan_issues'),0)
        self.assertEqual(count(self.db,'operational_snapshots'),1);self.assertEqual(count(self.db,'proposals'),1)
        self.assertEqual(p['manifest']['outputDigestSha256'],digest(r))
    def test_02_atomic_approval_and_idempotency(self):
        p=draft(self.db);a=apply(self.db,p);self.assertEqual(a['issuedGrams'],6000);self.assertEqual(balance(self.db),4000)
        self.assertEqual(count(self.db,'loan_issues'),3);self.assertEqual(count(self.db,'audit_events'),1)
        self.assertEqual(self.db.execute('SELECT sum(contractual_due_grams) FROM loan_issues').fetchone()[0],12000)
        self.assertEqual(self.db.execute('SELECT sum(eligible_unreserved_grams) FROM v_lot_physical_balances').fetchone()[0],2000)
        self.assertEqual(self.db.execute('SELECT global_revision FROM seed_banks').fetchone()[0],1)
        old=state(self.db);self.assertEqual(apply(self.db,p),a);self.assertEqual(old,state(self.db))
        with self.assertRaises(ContractError):apply_allocation(self.db,COORD,p['proposalId'],0,'key-1','Different reason')
        with self.assertRaises(ContractError):apply(self.db,p,'new-key')
        self.assertEqual(old,state(self.db));self.assertEqual(len(check_audit(self.db,BANK)),64)
    def test_03_rollback_at_every_boundary(self):
        p=draft(self.db);initial=state(self.db)
        for stage in ('after_approval','after_movement','after_loan','after_requests','after_audit','after_idempotency'):
            def fault(step):
                if step==stage:raise RuntimeError('injected '+stage)
            with self.subTest(stage=stage):
                with self.assertRaisesRegex(RuntimeError,'injected'):apply(self.db,p,fault_hook=fault)
                self.assertEqual(initial,state(self.db));self.assertFalse(self.db.in_transaction)
        self.assertEqual(apply(self.db,p)['issuedGrams'],6000)
    def test_04_stale_two_drafts(self):
        p,q=draft(self.db),draft(self.db);apply(self.db,p);before=state(self.db)
        with self.assertRaises(StaleProposal):apply(self.db,q,'key-2')
        self.assertEqual(before,state(self.db));self.assertEqual(balance(self.db),4000)
    def test_05_stale_quality_without_revision_change(self):
        p=draft(self.db);self.db.execute("UPDATE conservation_criteria SET max_test_age_days=1")
        with self.assertRaises(StaleProposal):apply(self.db,p)
        self.assertEqual(balance(self.db),10000);self.assertEqual(count(self.db,'loan_issues'),0)
    def test_06_stale_reserve_without_revision_change(self):
        p=draft(self.db);self.db.execute("UPDATE reserve_policies SET reserve_grams=3000 WHERE reserve_policy_id='floor-1'")
        with self.assertRaises(StaleProposal):apply(self.db,p)
        self.assertEqual(count(self.db,'loan_issues'),0)
    def test_07_stale_request_without_revision_change(self):
        p=draft(self.db);self.db.execute("UPDATE seed_requests SET requested_grams=7000 WHERE request_id='req-a'")
        with self.assertRaises(StaleProposal):apply(self.db,p)
    def test_08_stale_date_without_revision_change(self):
        p=draft(self.db);self.db.create_function('vg_as_of',0,lambda:'2026-12-04')
        with self.assertRaises(StaleProposal):apply(self.db,p)
    def test_09_role_denied(self):
        with self.assertRaises(ContractError):draft_allocation(self.db,VIEWER,BANK,SEASON,VAR,DUE)
        p=draft(self.db)
        with self.assertRaises(ContractError):apply_allocation(self.db,VIEWER,p['proposalId'],0,'key','Synthetic reason')
        self.assertEqual(count(self.db,'loan_issues'),0)
    def test_10_infeasible_and_no_write(self):
        self.db.execute('UPDATE seed_requests SET approved_min_grams=requested_grams');p=draft(self.db)
        self.assertEqual(p['result']['status'],'INFEASIBLE');self.assertEqual(p['result']['lotAssignments'],[])
        with self.assertRaises(ContractError):apply(self.db,p)
        self.assertEqual(balance(self.db),10000)
    def test_11_zero_demand_no_approval(self):
        self.db.execute("UPDATE seed_requests SET request_status='CANCELLED'");p=draft(self.db);self.assertIsNone(p['result']['metrics']['minFulfillmentRatio'])
        with self.assertRaises(ContractError):apply(self.db,p)
    def test_12_commitment_and_reserve_not_double_subtracted(self):
        reserve_lot(self.db,1000);p=draft(self.db);self.assertEqual(p['result']['metrics']['totalRecommendedGrams'],5000)
        r=reserve_preview(self.db,BANK,SEASON,VAR);self.assertEqual(r['result']['allocatableSurplusGrams'],5000)
        self.assertEqual(r['input']['eligibleMassGrams'],8000);self.assertEqual(r['input']['committedGrams'],1000)
        apply(self.db,p);self.assertEqual(self.db.execute('SELECT sum(eligible_unreserved_grams) FROM v_lot_physical_balances').fetchone()[0],2000)
    def test_13_lot_commitment_deficit_blocks_other_lot_issue(self):
        reserve_lot(self.db,4000);movement(self.db,'lot-1','loss',-2000)
        r=reserve_preview(self.db,BANK,SEASON,VAR);self.assertTrue(r['adapterDiagnostics']['distributionBlockedForReview']);self.assertEqual(r['adapterDiagnostics']['lotCommitmentReviewIds'],['lot-1'])
        with self.assertRaisesRegex(ContractError,'commitment'):draft(self.db)
    def test_14_expiry_and_latest_quality(self):
        self.db.execute("UPDATE seed_lots SET expiry_date_local='2026-12-03' WHERE lot_id='lot-1'")
        with transaction(self.db):d,_=project_allocation(self.db,BANK,SEASON,VAR,DUE)
        self.assertFalse(next(x for x in d['eligibleLots'] if x['lotId']=='lot-1')['qualityCurrentPassed']);self.assertEqual(sum(x['eligibleUnreservedGrams'] for x in d['eligibleLots']),3000)
        self.db.execute("UPDATE seed_lots SET expiry_date_local='2027-03-01' WHERE lot_id='lot-1'")
        self.db.execute("INSERT INTO quality_tests VALUES ('later','bank-1','lot-1','2026-12-01','OTHER',100,20,NULL,NULL,0,0,'fixture','FAILED',NULL,?)",(STAMP,))
        with transaction(self.db):d,_=project_allocation(self.db,BANK,SEASON,VAR,DUE)
        self.assertEqual(sum(x['eligibleUnreservedGrams'] for x in d['eligibleLots']),3000)
    def test_15_duplicate_active_criteria_fail_closed(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO conservation_criteria SELECT 'criteria-2',seed_bank_id,variety_id,2,low_stock_cutoff_grams,min_germination_ratio,max_test_age_days,min_representative_sample_grams,allowed_season_types_json,has_verified_backup,plot_cost_units,reviewed_by_actor,is_active,created_at_utc FROM conservation_criteria")
        self.assertEqual(count(self.db,'conservation_criteria'),1)
    def test_16_partial_request_scope_block(self):
        p=draft(self.db);apply(self.db,p)
        with self.assertRaisesRegex(ContractError,'partial-request'):draft(self.db)
    def test_17_fractional_contract_terms_no_write(self):
        self.db.execute('UPDATE bank_policies SET default_repayment_multiplier_num=3,default_repayment_multiplier_den=2')
        self.db.execute("UPDATE seed_requests SET requested_grams=1 WHERE request_id='req-a'");self.db.execute("UPDATE seed_requests SET request_status='CANCELLED' WHERE request_id='req-b'")
        p=draft(self.db);before=state(self.db)
        with self.assertRaisesRegex(ContractError,'fractional'):apply(self.db,p)
        self.assertEqual(before,state(self.db))
    def test_18_proposal_integrity_tamper(self):
        p=draft(self.db);self.db.execute("UPDATE proposals SET lines_json='[]' WHERE proposal_id=?",(p['proposalId'],))
        with self.assertRaisesRegex(ContractError,'stored proposal'):apply(self.db,p)
        self.assertEqual(balance(self.db),10000)
    def test_19_simulation_from_ledger(self):
        r=simulation_preview(self.db,BANK,SEASON,VAR,scenario=scenario(),opening_receipts_in_transit=False)
        self.assertEqual(r['input']['openingEligibleMassGrams'],8000);self.assertEqual(r['input']['openingHeldGrams'],2000)
        self.assertEqual(r['result']['status'],'COMPLETED');self.assertEqual(r['result']['horizonAnyShortageProb'],0)
        self.assertEqual([x['expectedClosingPhysicalGrams'] for x in r['result']['perSeasonStats']],[4000,10000]);self.assertEqual(balance(self.db),10000)
    def test_20_simulation_loan_cohorts(self):
        p=draft(self.db);apply(self.db,p);r=simulation_preview(self.db,BANK,SEASON,VAR,scenario=scenario(),opening_receipts_in_transit=False)
        self.assertEqual(sum(c['outstandingGrams'] for c in r['input']['openLoanCohorts']),12000)
        self.assertEqual(r['result']['perSeasonStats'][0]['expectedUnfulfilledGrams'],6000)
        self.assertEqual(r['result']['perSeasonStats'][1]['expectedActualReturnGrams'],12000)
    def test_21_simulation_unsupported_opening(self):
        for v in (True,None):
            with self.assertRaisesRegex(ContractError,'transit'):simulation_preview(self.db,BANK,SEASON,VAR,scenario=scenario(),opening_receipts_in_transit=v)
    def test_22_conservation_read_only(self):
        r=conservation_preview(self.db,BANK,SEASON,sources={VAR:{'sourceLotId':'lot-1','windowDaysRemaining':5}},net_plot_slots=1)
        self.assertEqual(r['result']['admittedShortlist'][0]['reservedGrams'],1000);self.assertEqual(balance(self.db),10000);self.assertEqual(count(self.db,'regeneration_reservations'),0)
        r=conservation_preview(self.db,BANK,SEASON,sources={VAR:{'sourceLotId':'lot-held','windowDaysRemaining':5}},net_plot_slots=1)
        self.assertEqual(r['result']['exceptionList'][0]['tier'],'REVIEW')
    def test_23_conservation_zero_day_block(self):
        with self.assertRaisesRegex(ContractError,'zero-day'):conservation_preview(self.db,BANK,SEASON,sources={VAR:{'sourceLotId':'lot-1','windowDaysRemaining':0}},net_plot_slots=1)
    def test_24_future_ledger_entry_blocks_historical_replay(self):
        movement(self.db,'lot-1','future',-1,day='2026-12-04')
        with self.assertRaisesRegex(ContractError,'future ledger'):draft(self.db)
    def test_25_worker_timeout_no_draft(self):
        before=state(self.db)
        with self.assertRaises(EngineTimeout):draft(self.db,timeout=0.001)
        self.assertEqual(before,state(self.db))
    def test_26_real_database_mode_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'real.sqlite';d=sqlite3.connect(p);d.create_function('vg_as_of',0,lambda:AS_OF);d.executescript(DDL.read_text());d.execute("INSERT INTO db_metadata VALUES(1,'0.2.1-provisional','REAL_OPERATIONAL',?,'Asia/Kolkata')",(STAMP,));d.commit();d.close()
            with self.assertRaisesRegex(ContractError,'only isolated'):open_db(p,AS_OF)
    def test_27_packet_single_lot_fragments(self):
        self.db.close();self.db=fixture(packet=True)
        movement(self.db,'lot-1','loss-1',-500);movement(self.db,'lot-2','loss-2',-500)
        p=draft(self.db);self.assertEqual(p['result']['metrics']['totalRecommendedGrams'],5000);self.assertTrue(all(x['assignedGrams']%1000==0 for x in p['result']['lotAssignments']))
        with self.assertRaisesRegex(ContractError,'packet'):simulation_preview(self.db,BANK,SEASON,VAR,scenario=scenario(),opening_receipts_in_transit=False)
    def test_28_concurrent_file_writers(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'lab.sqlite';d=fixture(path);p,q=draft(d),draft(d);d.close();bar=threading.Barrier(2);out=[]
            def worker(proposal,key):
                db=open_db(path,AS_OF)
                try:
                    bar.wait(timeout=10);a=apply(db,proposal,key);out.append(('applied',a['issuedGrams']))
                except StaleProposal:out.append(('stale',0))
                except Exception as e:out.append(('error',repr(e)))
                finally:db.close()
            a=threading.Thread(target=worker,args=(p,'p'));b=threading.Thread(target=worker,args=(q,'q'));a.start();b.start();a.join(20);b.join(20)
            self.assertFalse(a.is_alive() or b.is_alive());self.assertCountEqual(out,[('applied',6000),('stale',0)])
            d=open_db(path,AS_OF);self.assertEqual(balance(d),4000);self.assertEqual(count(d,'coordinator_approvals'),1);self.assertEqual(d.execute('PRAGMA integrity_check').fetchone()[0],'ok');d.close()
class BoundaryTests(unittest.TestCase):
    def golden(self,name):return json.loads((ROOT/'upstream/astra/golden_fixtures'/f'{name}.json').read_text())
    def test_29_all_four_golden_worker_calls(self):
        for name in ('allocation','reserve','simulation','conservation'):
            with self.subTest(module=name):
                r,m=execute(name,self.golden(name));self.assertEqual(m['outputDigestSha256'],digest(r))
    def test_30_false_optimality_detected(self):
        d=self.golden('allocation');d['allocationObjective']='MAX_MIN';r=evaluate('allocation',d)
        r['lines'][0].update(recommendedGrams=6,fulfillmentRatio=1);r['lines'][1].update(recommendedGrams=0,fulfillmentRatio=0,recommendedPackets=None);r['lotAssignments']=[{'requestId':'a','lotId':'l','assignedGrams':6}];r['metrics']['minFulfillmentRatio']=0
        with self.assertRaisesRegex(ContractError,'max-min'):validate_output('allocation',d,r)
    def test_31_bad_metrics_and_assignment(self):
        d=self.golden('allocation');r=evaluate('allocation',d)
        for field in ('totalRecommendedGrams','unmetGrams'):
            b=copy.deepcopy(r);b['metrics'][field]+=1
            with self.assertRaises(ContractError):validate_output('allocation',d,b)
        b=copy.deepcopy(r);b['lotAssignments'][0]['assignedGrams']+=1
        with self.assertRaises(ContractError):validate_output('allocation',d,b)
    def test_32_false_infeasible(self):
        d=self.golden('allocation');r=evaluate('allocation',d);r['status']='INFEASIBLE'
        with self.assertRaises(ContractError):validate_output('allocation',d,r)
    def test_33_false_simulation_interval(self):
        d=self.golden('simulation');r=evaluate('simulation',d);r['horizonWilsonCi95']=[0,1]
        with self.assertRaisesRegex(ContractError,'Wilson'):validate_output('simulation',d,r)
    def test_34_invalid_conservation_output(self):
        d=self.golden('conservation');r=evaluate('conservation',d);r['admittedShortlist'][0]['reservedGrams']+=1
        with self.assertRaisesRegex(ContractError,'capacity'):validate_output('conservation',d,r)
    def test_35_invalid_reserve_output(self):
        d=self.golden('reserve');r=evaluate('reserve',d);r['allocatableSurplusGrams']+=1
        with self.assertRaisesRegex(ContractError,'reserve arithmetic'):validate_output('reserve',d,r)
    def test_36_duplicate_ids_and_strict_units(self):
        d=self.golden('allocation');d['eligibleLots'].append(copy.deepcopy(d['eligibleLots'][0]))
        with self.assertRaises(EngineRejected):execute('allocation',d)
        d=self.golden('allocation');d['requests'][0]['requestedGrams']=6.0
        with self.assertRaises(ValidationError):validate_input('allocation',d)
    def test_37_input_resource_bounds(self):
        d=self.golden('allocation');d['requests'][0]['requestedGrams']=10**13
        with self.assertRaises(ContractError):validate_input('allocation',d)
        d=self.golden('simulation');d['numPaths']=10001
        with self.assertRaises(ValidationError):validate_input('simulation',d)
    def test_38_engine_metadata_tamper(self):
        d=self.golden('allocation');r=evaluate('allocation',d);r['inputDigestSha256']='0'*64
        with self.assertRaisesRegex(ContractError,'snapshot identity'):validate_output('allocation',d,r)
    def test_39_exact_maxmin_certificate_small_grid(self):
        from itertools import product
        d=self.golden('allocation');d['allocationObjective']='MAX_MIN';cases=0
        for a,b in product(range(1,7),repeat=2):
            for c in range(a+b+1):
                p=copy.deepcopy(d);p['eligibleLots'][0]['eligibleUnreservedGrams']=c;p['reservePolicy']['reserveGrams']=0;p['requests'][0]['requestedGrams']=a;p['requests'][1]['requestedGrams']=b
                r=evaluate('allocation',p);validate_output('allocation',p,r);cases+=1
        self.assertEqual(cases,288)
if __name__=='__main__':unittest.main(verbosity=2)
