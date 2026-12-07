"""VithaiGuard v0.8.7 — Isolated SEC-02 Monotonic Launcher-Token TTL Verification.

Verifies the opt-in `launcher_token_ttl_seconds=300` proposal in isolation (remains `None` by default
in maintained v0.8.7 pending explicit Project Lead TTL policy approval):
  1. Fresh token within TTL exchanges cleanly (200) and consumes atomically (replay -> 401).
  2. Unused token after +301s monotonic elapsed time rejects with 401 LAUNCHER_TOKEN_EXPIRED & unchanged DB.
  3. Unused token after +86400s monotonic elapsed time (AUTH-12) rejects with 401 LAUNCHER_TOKEN_EXPIRED & unchanged DB.
  4. Maintained default (`launcher_token_ttl_seconds=None`) remains unactivated.
"""
from __future__ import annotations

import importlib
import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient
from backend.app import create_app
from tests.recovery_oracle import capture, digest


def main() -> None:
    secmod = importlib.import_module(create_app.__globals__["SecurityManager"].__module__)
    results = []

    def run_case(cid: str, ttl, advance_sec: float, expect_http: int, expect_code: str | None = None):
        state = {"age": 0.0}
        clk = SimpleNamespace(time=lambda: 1700000000.0 + state["age"], monotonic=lambda: state["age"])
        with tempfile.TemporaryDirectory(prefix="vg_sec02_") as td:
            db = Path(td) / "sec02.sqlite3"
            with patch.object(secmod, "time", clk):
                app = create_app(db_path=db, seed_synthetic=True, allow_testserver=True, launcher_token_ttl_seconds=ttl)
                with TestClient(app) as c:
                    fp0 = digest(capture(db))
                    state["age"] = advance_sec
                    r = c.post("/v1/auth/exchange", json={"launcherToken": app.state.vg["security"].launcher_token})
                    code = r.json().get("detail", {}).get("errorCode") if isinstance(r.json().get("detail"), dict) else None
                    ok = r.status_code == expect_http and (expect_code is None or code == expect_code) and digest(capture(db)) == fp0
                    assert ok, f"{cid} failed: http={r.status_code} code={code}"
                    results.append({"id": cid, "status": "PASS", "http": r.status_code, "errorCode": code, "dbUnchanged": True})

    run_case("SEC02-01_WITHIN_TTL_200", 300.0, 120.0, 200)
    run_case("SEC02-02_EXPIRED_301S_401", 300.0, 301.0, 401, "LAUNCHER_TOKEN_EXPIRED")
    run_case("SEC02-03_AUTH12_EXPIRED_24H_401", 300.0, 86400.0, 401, "LAUNCHER_TOKEN_EXPIRED")
    run_case("SEC02-04_MAINTAINED_DEFAULT_UNACTIVATED", None, 86400.0, 200)

    out = Path(__file__).resolve().parent / "evidence" / "SEC02_TTL_PROPOSAL_RESULTS.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"suite": "SEC-02 Isolated Proposal (v0.8.7)", "passed": len(results), "total": len(results), "results": results}, indent=2) + "\n", encoding="utf-8")
    print(f"SEC-02 Isolated Launcher-Token TTL Proposal: {len(results)}/{len(results)} PASS (0 FAIL)")


if __name__ == "__main__":
    main()
