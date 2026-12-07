"""Runs unchanged original 12 acceptance journeys through acceptance_http_adapter.py."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

CAND_ROOT = Path(__file__).resolve().parent.parent
BRIDGE_DIR = CAND_ROOT / "engine" / "bridge_v04"
sys.path.insert(0, str(BRIDGE_DIR / "acceptance_baseline"))
import run_acceptance  # noqa: E402

ADAPTER = Path(__file__).resolve().parent / "acceptance_http_adapter.py"
FIXTURES = BRIDGE_DIR / "acceptance_baseline" / "fixtures" / "journeys.json"
BLOCKED = {
    "IA-07": "BLOCKED_BY_POLICY_C05: Operational return settlement disabled pending Project Lead approval of C05 (isolated synthetic proof verified in c05_candidate/).",
    "IA-08": "BLOCKED_BY_POLICY_B_PART: Partial-request continuation disabled pending Project Lead approval of cumulative fairness denominator (isolated synthetic proof verified in partial_candidate/).",
}


def main() -> int:
    data = json.loads(FIXTURES.read_text(encoding="utf-8"))
    results = []
    for case in data["cases"]:
        cid = case["id"]
        if cid in BLOCKED:
            results.append({"case_id": cid, "status": "BLOCKED", "reason": BLOCKED[cid]})
            continue
        req = {"protocol": "vg-acceptance/0.1", "case_id": cid, "setup": case["setup"], "steps": case["steps"]}
        proc = subprocess.run(
            [sys.executable, str(ADAPTER)],
            input=json.dumps(req),
            capture_output=True,
            text=True,
            timeout=30,
        )
        if proc.returncode != 0:
            results.append({"case_id": cid, "status": "FAIL", "stderr": proc.stderr[-500:]})
            continue
        obs_payload = json.loads(proc.stdout)
        errs = run_acceptance.check_case(case, obs_payload)
        results.append({"case_id": cid, "status": "PASS" if not errs else "FAIL", "errors": errs})

    counts = {k: sum(1 for r in results if r["status"] == k) for k in ("PASS", "FAIL", "BLOCKED")}
    out = {"summary": counts, "cases": results}
    (CAND_ROOT / "evidence" / "HTTP_ACCEPTANCE_RESULTS.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))
    return 0 if counts["FAIL"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
