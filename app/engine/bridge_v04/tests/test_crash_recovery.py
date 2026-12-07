import sys,unittest,tempfile,subprocess,os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from fixtures import *
from ledger_bridge import *
class CrashTests(unittest.TestCase):
    def test_process_exit_after_movement_then_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'recovery.sqlite';db=fixture(path);actor=Actor('fixture-coord','coordinator');p=draft_allocation(db,actor,BANK,SEASON,VAR,DUE);db.close()
            script='''import os,sys\nfrom ledger_bridge import open_db,Actor,apply_allocation\ndb=open_db(sys.argv[1],sys.argv[2])\ndef fault(stage):\n    if stage=='after_movement':os._exit(73)\napply_allocation(db,Actor('fixture-coord','coordinator'),sys.argv[3],0,'crash-key','Fixture approval',fault_hook=fault)\n'''
            child=subprocess.run([sys.executable,'-c',script,str(path),AS_OF,p['proposalId']],cwd=ROOT,timeout=20,capture_output=True,text=True)
            self.assertEqual(child.returncode,73,child.stderr)
            db=open_db(path,AS_OF)
            try:
                self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0],'ok')
                self.assertEqual(db.execute('SELECT sum(delta_grams) FROM stock_movements').fetchone()[0],10000)
                for table in ('loan_issues','coordinator_approvals','idempotency_records','audit_events'):self.assertEqual(db.execute(f'SELECT count(*) FROM {table}').fetchone()[0],0)
                self.assertEqual(db.execute('SELECT global_revision FROM seed_banks').fetchone()[0],0)
                self.assertEqual(db.execute('SELECT proposal_status FROM proposals').fetchone()[0],'DRAFT')
                a=apply_allocation(db,actor,p['proposalId'],0,'crash-key','Fixture approval');self.assertEqual(a['issuedGrams'],6000)
                self.assertEqual(db.execute('SELECT sum(delta_grams) FROM stock_movements').fetchone()[0],4000)
            finally:db.close()
if __name__=='__main__':unittest.main(verbosity=2)
