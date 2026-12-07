"""Run unchanged v0.1 expectations for supported cases; report other cases blocked."""
import sys,json,subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent;sys.path.insert(0,str(ROOT/'acceptance_baseline'))
from run_acceptance import load_cases,request_for,check_case
from datetime import datetime,timezone
BLOCKED={'IA-07':'Original fixture credits quarantined receipt immediately; C05 remains unapproved. Separate delayed-credit candidate tested, no expectation altered.','IA-08':'Original action requires full loss-posting and partial-request continuation policy. Reserve deficit preview and no-issue behavior are separately tested; no substitution for original journey.','IA-12':'No actual application import handler or real-workspace import pipeline exists in the lab. Synthetic DB mode rejection is separately tested.'}
def run():
    results=[];raw={}
    for case in load_cases():
        cid=case['id'];t=time.monotonic()
        if cid in BLOCKED:results.append({'id':cid,'status':'BLOCKED','reason':BLOCKED[cid]});continue
        try:
            p=subprocess.run([sys.executable,str(ROOT/'acceptance_adapter.py')],input=json.dumps(request_for(case)),capture_output=True,text=True,timeout=30)
            if p.returncode:raise RuntimeError(p.stderr[-2000:])
            actual=json.loads(p.stdout);raw[cid]=actual;errors=check_case(case,actual)
        except Exception as e:errors=[repr(e)]
        results.append({'id':cid,'status':'FAIL' if errors else 'PASS','errors':errors,'durationSeconds':round(time.monotonic()-t,3)})
    summary={k:sum(x['status']==k for x in results) for k in ('PASS','FAIL','BLOCKED')}
    report={'scope':'synthetic bridge only; original expectations unchanged; not production','executedAtUtc':datetime.now(timezone.utc).isoformat(),'summary':summary,'results':results}
    (ROOT/'evidence/original_journeys.json').write_text(json.dumps(report,indent=2)+'\n');(ROOT/'evidence/original_journey_observations.json').write_text(json.dumps(raw,indent=2)+'\n');print(summary)
    return 1 if summary['FAIL'] else 0
if __name__=='__main__':sys.exit(run())
