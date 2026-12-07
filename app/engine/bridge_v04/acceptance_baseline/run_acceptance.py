"""Independent black-box acceptance runner; Python standard library only."""
import argparse,json,subprocess,sys,pathlib,time
ROOT=pathlib.Path(__file__).resolve().parent
PROTOCOL='vg-acceptance/0.1'
def compare(expected,actual,path='$'):
    if isinstance(expected,dict):
        if not isinstance(actual,dict): return [f'{path}: expected object']
        errors=[]
        for key,val in expected.items():
            errors.extend(compare(val,actual[key],f'{path}.{key}') if key in actual else [f'{path}.{key}: missing'])
        # allocations are exact mappings, not subsets
        if path.endswith('.allocations') and set(actual)!=set(expected): errors.append(f'{path}: unexpected allocation keys')
        return errors
    if type(expected) is not type(actual) or expected!=actual: return [f'{path}: expected {expected!r}, observed {actual!r}']
    return []
def invariant_errors(response):
    if not isinstance(response,dict):return ['response must be an object']
    s=response.get('state',{});errors=[]
    if not isinstance(s,dict):return ['state must be object']
    for k in ('physical_g','eligible_g','issued_g','received_g','contractual_outstanding_g','revision'):
        if type(s.get(k)) is not int or s[k]<0:errors.append(f'state.{k}: nonnegative integer required')
    if not errors and s['eligible_g']>s['physical_g']:errors.append('eligible mass exceeds physical mass')
    a=response.get('allocations',{})
    if not isinstance(a,dict) or any(type(v) is not int or v<0 for v in a.values()):errors.append('invalid allocation map')
    return errors
def check_case(case,res):
    if not isinstance(res,dict):return ['adapter response must be object']
    if res.get('protocol')!=PROTOCOL or res.get('case_id')!=case['id']:return ['protocol or case ID mismatch']
    results=res.get('observations')
    if not isinstance(results,list) or len(results)!=len(case['steps']):return ['wrong observation count']
    errors=[]
    for i,(step,obs) in enumerate(zip(case['steps'],results),1):
        errors.extend(f'step {i}: {e}' for e in compare(step['expect'],obs)+invariant_errors(obs))
    return errors
def request_for(case):return {'protocol':PROTOCOL,'case_id':case['id'],'setup':case['setup'],'steps':[{'action':s['action'],'args':s['args']} for s in case['steps']]}
def load_cases():return json.loads((ROOT/'fixtures/journeys.json').read_text())['cases']
def run(command,timeout):
    results=[]
    for case in load_cases():
        t=time.monotonic()
        try:
            r=subprocess.run(command,input=json.dumps(request_for(case)),text=True,capture_output=True,timeout=timeout,check=False)
            if r.returncode: raise RuntimeError(f'adapter exited {r.returncode}')
            errors=check_case(case,json.loads(r.stdout))
        except (OSError,ValueError,RuntimeError,subprocess.TimeoutExpired) as e:errors=[f'{type(e).__name__}: {e}']
        results.append({'id':case['id'],'status':'FAIL' if errors else 'PASS','errors':errors,'duration_ms':round((time.monotonic()-t)*1000,2)})
    return results
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--report',default='acceptance_result.json');parser.add_argument('--timeout',type=float,default=30);parser.add_argument('adapter',nargs=argparse.REMAINDER);a=parser.parse_args();cmd=a.adapter[1:] if a.adapter[:1]==['--'] else a.adapter
    if not cmd:parser.error('provide adapter command after --')
    results=run(cmd,a.timeout);report={'protocol':PROTOCOL,'evidence_scope':'supplied adapter only; not independent product acceptance','results':results,'passed':sum(x['status']=='PASS' for x in results),'total':len(results)};pathlib.Path(a.report).write_text(json.dumps(report,indent=2)+'\n');print(f"{report['passed']}/{report['total']} adapter journeys passed");sys.exit(0 if report['passed']==report['total'] else 1)
