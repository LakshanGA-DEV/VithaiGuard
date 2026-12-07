"""Private subprocess entry: only fixed, bundled reference engine is loaded."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/'upstream/astra'))
from reference_engine import evaluate
from bridge_semantics import canonical
try:
    request=json.loads(sys.stdin.read())
    print(canonical(evaluate(request['module'],request['payload'])))
except Exception as e:
    print(f'{type(e).__name__}: {e}',file=sys.stderr)
    sys.exit(2)
