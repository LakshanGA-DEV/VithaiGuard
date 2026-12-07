"""Bounded subprocess and independent validation of bundled Astra DTOs."""
import json,sys,subprocess,platform,hashlib,time
from pathlib import Path
from importlib.metadata import version
from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.validators import extend
from functools import lru_cache
from bridge_semantics import bounds,canonical,require,validate_result,ContractError,digest
ROOT=Path(__file__).resolve().parent
MODULES=('allocation','reserve','simulation','conservation')
class EngineTimeout(ContractError): pass
class EngineRejected(ContractError): pass
@lru_cache(None)
def schema_validator(name):
    schema=json.loads((ROOT/'upstream/astra/COMPUTATIONAL_SCHEMAS'/f'{name}.schema.json').read_text())
    Validator=extend(Draft202012Validator,type_checker=Draft202012Validator.TYPE_CHECKER.redefine('integer',lambda checker,value:type(value) is int))
    return Validator(schema,format_checker=FormatChecker())

def validate_input(module,payload):
    require(module in MODULES,'unknown module');bounds(payload)
    require(len(canonical(payload).encode())<=1_000_000,'input too large')
    schema_validator(module+'_input').validate(payload)
    if module=='allocation': require(len(payload['requests'])<=1000 and len(payload['eligibleLots'])<=1000,'allocation count bound')
    if module=='conservation': require(len(payload['candidates'])<=200,'conservation count bound')
    if module=='simulation': require(len(payload['openLoanCohorts'])<=1000 and len(payload['exogenousShockSpec']['states'])<=32,'simulation count bound')

def validate_output(module,payload,result):
    schema_validator(module+'_output').validate(result)
    validate_result(module,payload,result)

def execute(module,payload,timeout=12):
    validate_input(module,payload)
    require(type(timeout) in (float,int) and 0<timeout<=60,'invalid worker timeout')
    t=time.monotonic()
    try:
        proc=subprocess.run([sys.executable,str(ROOT/'engine_worker.py')],input=canonical({'module':module,'payload':payload}),capture_output=True,text=True,encoding='utf-8',timeout=timeout,cwd=ROOT)
    except subprocess.TimeoutExpired as e: raise EngineTimeout('worker deadline exceeded; no result actionable') from e
    if proc.returncode: raise EngineRejected(f'worker rejected input or failed: {proc.stderr[:500]}')
    require(len(proc.stdout.encode())<=4_000_000,'worker result too large')
    result=json.loads(proc.stdout);validate_output(module,payload,result)
    manifest={'contractVersion':'1.0.0-review','module':module,'inputDigestSha256':digest(payload),'outputDigestSha256':digest(result),'engineSourceSha256':hashlib.sha256((ROOT/'upstream/astra/reference_engine/__init__.py').read_bytes()).hexdigest(),'python':platform.python_version(),'jsonschema':version('jsonschema'),'platform':platform.platform(),'workerElapsedSeconds':round(time.monotonic()-t,6)}
    return result,manifest
