"""Workstream 5 & 10 Automated Verification: 46/46 OpenAPI Route Parity, Auth/CSRF/Schema Checks,
and 14/14 Required Bilingual Mathematical Explanation Parameters."""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app import create_app

REQUIRED_PARAMS = {
    "INSUFFICIENT_CAPACITY": ["capacityUnits"],
    "LOT_EXCLUDED": ["lotId"],
    "NO_TRIGGER": ["varietyId"],
    "PATH_FAILED": ["failedPaths"],
    "PLOT_LIMIT": ["varietyId"],
    "PRECISION_TARGET": ["halfWidth"],
    "QUALITY_REVIEW": ["varietyId"],
    "RATIONED": ["unmetGrams"],
    "RESERVE_BINDING": ["reserveGrams"],
    "RESERVE_DEFICIT": ["deficitGrams"],
    "SEED_LIMIT": ["varietyId"],
    "STOCK_URGENT": ["varietyId"],
    "TIME_LIMIT": ["limitMs"],
    "WINDOW_CLOSED": ["varietyId"],
}


def run_closure_check() -> dict:
    spec = yaml.safe_load((ROOT / "contracts/PROVISIONAL_OPENAPI.yaml").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as td:
        app = create_app(db_path=Path(td) / "c.sqlite3", seed_synthetic=True, allow_testserver=True)
        live = app.openapi()

    live_ops = set()
    for p, item in live.get("paths", {}).items():
        if p.startswith("/v1/"):
            for m in item:
                if m.upper() in {"GET", "POST", "PUT", "PATCH", "DELETE"}:
                    live_ops.add((m.upper(), p))

    spec_ops = set()
    unmet = []
    for p, item in spec.get("paths", {}).items():
        if p.startswith("/v1/"):
            for m, op in item.items():
                mu = m.upper()
                if mu not in {"GET", "POST", "PUT", "PATCH", "DELETE"}:
                    continue
                spec_ops.add((mu, p))
                if "security" not in op:
                    unmet.append({"rule": "AUTH_DECLARATION", "op": f"{mu} {p}"})
                resps = op.get("responses", {})
                has_2xx = any(str(k).startswith("2") for k in resps)
                has_err = any(str(k).startswith(("4", "5")) for k in resps)
                if not has_2xx:
                    unmet.append({"rule": "SUCCESS_STATUS_DECLARED", "op": f"{mu} {p}"})
                if not has_err:
                    unmet.append({"rule": "ERROR_STATUS_DECLARED", "op": f"{mu} {p}"})
                for code, robj in resps.items():
                    if str(code).startswith("2"):
                        content = robj.get("content", {})
                        if not content or not any(v.get("schema") for v in content.values()):
                            unmet.append({"rule": "RESPONSE_SCHEMA", "op": f"{mu} {p} {code}"})
                if mu in {"POST", "PUT", "PATCH", "DELETE"} and op.get("security"):
                    csrf_params = [
                        x for x in op.get("parameters", [])
                        if isinstance(x, dict) and x.get("in") == "header" and x.get("name") == "X-VG-CSRF"
                    ]
                    if not csrf_params or not any(x.get("required") is True for x in csrf_params):
                        unmet.append({"rule": "CSRF_DECLARATION", "op": f"{mu} {p}"})

    doc_only = sorted(f"{m} {p}" for m, p in (spec_ops - live_ops))
    run_only = sorted(f"{m} {p}" for m, p in (live_ops - spec_ops))

    # Localization 14 required params check
    en_d = json.loads((ROOT / "localization/en.json").read_text(encoding="utf-8"))
    ta_d = json.loads((ROOT / "localization/ta.json").read_text(encoding="utf-8"))
    missing_params = []
    for code, req_list in REQUIRED_PARAMS.items():
        k = f"astra.code.{code}"
        for prm in req_list:
            tok = "{" + prm + "}"
            if tok not in en_d.get(k, ""):
                missing_params.append({"lang": "en", "code": code, "param": prm})
            if tok not in ta_d.get(k, ""):
                missing_params.append({"lang": "ta", "code": code, "param": prm})

    result = {
        "suite": "Workstream 5 & 10 — OpenAPI Contract & 14-Parameter Explanation Closure",
        "live_v1_operations": len(live_ops),
        "documented_v1_operations": len(spec_ops),
        "documented_only": doc_only,
        "runtime_only": run_only,
        "unmet_contract_checks": len(unmet),
        "missing_explanation_parameters": len(missing_params),
        "status": "PASS" if (not doc_only and not run_only and not unmet and not missing_params) else "FAIL",
    }
    (ROOT / "evidence/OPENAPI_CONTRACT_CLOSURE.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    assert result["status"] == "PASS", json.dumps(result, indent=2)
    print(json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    run_closure_check()
