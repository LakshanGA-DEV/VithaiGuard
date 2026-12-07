import sys,unittest,sqlite3,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from ledger_bridge import *
from c05_candidate import install_on_disposable_fixture,record_intake,resolve_intake
from fixtures import *
from bridge_semantics import ContractError
COORD=Actor('fixture-coord','coordinator')
class C05Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base=fixture();p=draft_allocation(cls.base,COORD,BANK,SEASON,VAR,DUE);a=apply_allocation(cls.base,COORD,p['proposalId'],0,'key','Synthetic approval');cls.loan=a['loanIds'][0]
    @classmethod
    def tearDownClass(cls):cls.base.close()
    def setUp(self):
        self.db=sqlite3.connect(':memory:',isolation_level=None);self.db.row_factory=sqlite3.Row;self.db.create_function('vg_as_of',0,lambda:AS_OF);self.base.backup(self.db);self.db.execute('PRAGMA foreign_keys=ON');self.db.execute('PRAGMA recursive_triggers=ON')
    def tearDown(self):self.db.close()
    def install(self):install_on_disposable_fixture(self.db)
    def intake(self,g=5000,rev=1,key='receipt',**kw):return record_intake(self.db,COORD,self.loan,g,rev,key,'Synthetic receipt',**kw)
    def add_quality(self,x,verdict='PASSED',test_id='quality',germ=None):
        self.db.execute('INSERT INTO quality_tests VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(test_id,BANK,x['lotId'],AS_OF,'OTHER',100,(90 if verdict=='PASSED' else 10) if germ is None else germ,None,None,0,0,'fixture',verdict,None,STAMP));return test_id
    def decide(self,x,test_id='quality',disp='ACCEPTED',rev=2,key='decision',**kw):return resolve_intake(self.db,COORD,x['intakeId'],test_id,disp,rev,key,'Synthetic disposition',**kw)
    def balance(self):return dict(self.db.execute('SELECT * FROM lab_loan_balances WHERE loan_id=?',(self.loan,)).fetchone())
    def mass(self):return self.db.execute('SELECT sum(delta_grams) FROM stock_movements').fetchone()[0]
    def count(self,t):return self.db.execute(f'SELECT count(*) FROM {t}').fetchone()[0]
    def test_01_original_cannot_encode_pending_without_false_excess(self):
        # Demonstrate on actual original DDL, not merely inspect its CHECK clause.
        self.db.execute('INSERT INTO seed_lots VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',('return-lot',BANK,VAR,'RL',AS_OF,None,'LOAN_RETURN_RECEIPT','UNTESTED','QUARANTINED','SYNTHETIC_FIXTURE',0,STAMP))
        self.db.execute('INSERT INTO stock_movements VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',('return-move',BANK,'return-lot',None,'LOAN_RETURN_RECEIPT',5000,'receipt-legacy',1,None,'fixture',AS_OF,'Synthetic receipt','SYNTHETIC_FIXTURE',STAMP))
        sql='INSERT INTO return_receipts VALUES(?,?,?,?,?,?,?,?,?,?,?,?)'
        params=('receipt-legacy',BANK,self.loan,'return-lot','return-move',AS_OF,5000,0,0,'QUARANTINED',0,None,STAMP)
        # 13 columns in original; a zero excess and zero credit cannot partition 5000 g.
        sql='INSERT INTO return_receipts VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)'
        with self.assertRaises(sqlite3.IntegrityError):self.db.execute(sql,params)
        self.db.execute(sql,params[:8]+(5000,)+params[9:]);self.assertEqual(self.db.execute('SELECT excess_grams FROM return_receipts').fetchone()[0],5000)
        with self.assertRaises(sqlite3.IntegrityError):self.db.execute('UPDATE return_receipts SET applied_to_contract_grams=5000,excess_grams=0')
        with self.assertRaises(ContractError):self.install()
    def test_02_pending_no_debt_credit_or_excess(self):
        self.install();x=self.intake();b=self.balance();self.assertEqual(b['outstanding_grams'],8000);self.assertEqual(b['pending_received_grams'],5000);self.assertEqual(self.mass(),9000)
        self.assertEqual(self.db.execute('SELECT eligible_unreserved_grams FROM v_lot_physical_balances WHERE lot_id=?',(x['lotId'],)).fetchone()[0],0)
        self.assertEqual(self.intake(),x);self.assertEqual(self.mass(),9000);self.assertEqual(self.count('lab_return_intakes'),1)
        with self.assertRaises(ContractError):self.intake(g=4000)
    def test_03_accept_later_no_second_physical_receipt(self):
        self.install();x=self.intake();self.add_quality(x);before=self.mass();r=self.decide(x);self.assertEqual((r['creditedGrams'],r['outstandingGrams'],r['excessGrams']),(5000,3000,0));self.assertEqual(self.mass(),before)
        self.assertEqual(self.balance()['pending_received_grams'],0);self.assertEqual(self.decide(x),r);self.assertEqual(self.count('lab_return_decisions'),1)
        with self.assertRaises(ContractError):self.decide(x,rev=3,key='second')
        self.assertEqual(self.db.execute('SELECT loan_status FROM loan_issues WHERE loan_id=?',(self.loan,)).fetchone()[0],'PARTIALLY_SETTLED')
        self.assertEqual(len(check_audit(self.db,BANK)),64)
    def test_04_excess_credit_capped_at_debt(self):
        self.install();x=self.intake(10000);self.add_quality(x);r=self.decide(x);self.assertEqual((r['creditedGrams'],r['excessGrams'],r['outstandingGrams']),(8000,2000,0));self.assertEqual(self.mass(),14000)
        self.assertEqual(self.db.execute('SELECT loan_status FROM loan_issues WHERE loan_id=?',(self.loan,)).fetchone()[0],'SETTLED')
    def test_05_reject_no_credit(self):
        self.install();x=self.intake();self.add_quality(x,'FAILED');r=self.decide(x,disp='REJECTED');self.assertEqual((r['creditedGrams'],r['rejectedGrams'],r['outstandingGrams']),(0,5000,8000));self.assertEqual(self.mass(),9000)
    def test_06_failed_or_missing_quality_cannot_accept(self):
        self.install();x=self.intake();self.add_quality(x,'FAILED');
        for test in ('missing','quality'):
            with self.assertRaises(sqlite3.IntegrityError):self.decide(x,test_id=test)
        self.assertEqual(self.balance()['pending_received_grams'],5000);self.assertEqual(self.balance()['outstanding_grams'],8000)
    def test_07_later_failed_test_blocks_old_pass(self):
        self.install();x=self.intake();self.add_quality(x,test_id='pass');self.add_quality(x,'FAILED','zz-later')
        with self.assertRaises(sqlite3.IntegrityError):self.decide(x,test_id='pass')
    def test_08_no_excess_policy_fails_closed(self):
        self.install();x=self.intake(10000);self.add_quality(x);self.db.execute('UPDATE bank_policies SET allow_excess_return=0')
        with self.assertRaises(sqlite3.IntegrityError):self.decide(x)
        self.assertEqual(self.balance()['outstanding_grams'],8000)
    def test_09_stale_revision(self):
        self.install();x=self.intake();self.add_quality(x)
        with self.assertRaises(ContractError):self.decide(x,rev=1)
        self.assertEqual(self.count('lab_return_decisions'),0)
    def test_10_intake_rollback(self):
        self.install();before=self.mass();lots=self.count('seed_lots')
        def fault(step):raise RuntimeError(step)
        with self.assertRaises(RuntimeError):self.intake(fault_hook=fault)
        self.assertEqual((self.mass(),self.count('seed_lots'),self.count('lab_return_intakes')),(before,lots,0))
        self.assertEqual(self.db.execute('SELECT global_revision FROM seed_banks').fetchone()[0],1)
    def test_11_credit_rollback(self):
        self.install();x=self.intake();self.add_quality(x)
        def fault(step):raise RuntimeError(step)
        with self.assertRaises(RuntimeError):self.decide(x,fault_hook=fault)
        self.assertEqual(self.balance()['outstanding_grams'],8000);self.assertEqual(self.balance()['pending_received_grams'],5000);self.assertEqual(self.count('lab_return_decisions'),0)
        self.assertEqual(self.db.execute('SELECT global_revision FROM seed_banks').fetchone()[0],2)
    def test_12_waiver_cannot_exceed_residual(self):
        self.install();x=self.intake();self.add_quality(x);self.decide(x)
        with self.assertRaises(sqlite3.IntegrityError):self.db.execute('UPDATE loan_issues SET waived_grams=3001 WHERE loan_id=?',(self.loan,))
    def test_13_candidate_restricts_release_and_baseline_bridge(self):
        self.install();x=self.intake();self.add_quality(x);self.decide(x)
        with self.assertRaises(sqlite3.IntegrityError):self.db.execute("UPDATE seed_lots SET quality_test_status='PASSED',distribution_eligibility='ELIGIBLE' WHERE lot_id=?",(x['lotId'],))
        with self.assertRaises(ContractError):reserve_preview(self.db,BANK,SEASON,VAR)
    def test_14_immutable_events(self):
        self.install();x=self.intake();self.add_quality(x);self.decide(x)
        for sql in ('UPDATE lab_return_intakes SET received_grams=1','DELETE FROM lab_return_intakes','UPDATE lab_return_decisions SET credited_grams=1','DELETE FROM lab_return_decisions'):
            with self.assertRaises(sqlite3.IntegrityError):self.db.execute(sql)
    def test_15_changed_physical_quantity_requires_separate_policy(self):
        self.install();x=self.intake();self.add_quality(x);movement(self.db,x['lotId'],'later-loss',-100)
        with self.assertRaises(sqlite3.IntegrityError):self.decide(x)
    def test_16_non_disposable_file_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=fixture(Path(tmp)/'file.sqlite')
            try:
                with self.assertRaises(ContractError):install_on_disposable_fixture(db)
            finally:db.close()
if __name__=='__main__':unittest.main(verbosity=2)
