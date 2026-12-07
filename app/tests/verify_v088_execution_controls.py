"""VithaiGuard v0.8.8 — Focused Execution Closure Controls.

Verifies:
1. Health cache hardening (Cache-Control: no-store, Vary: Cookie) and restore-distinct workspaceEpoch.
2. Exact API contract parity (health.dbMode, /v1/locales/ta with 25 [VERIFY] flags).
3. SEC-02 TTL hardening (>= exact deadline, invalid 0/-1/NaN/inf/bool rejection, atomic concurrency, default None unactivated).
4. Strict C05 provenance verification (requires ACCEPTED_FULL/ACCEPTED_PARTIAL + linked return_receipts + LOAN_RETURN_RECEIPT + exact grams).
5. Launcher port-zero nonzero allocation and CLI --launcher-token-ttl-seconds wiring.
"""
from __future__ import annotations

import concurrent.futures
import math
import sqlite3
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient

from backend.app import create_app
from backend.domain_integrity import verify_ledger_consistency
from backend.experimental_policies import c05_record_physical_intake, c05_resolve_quality_settlement
from backend.security import SecurityManager
from launcher.start_local import find_available_port, parse_args


def test_health_cache_and_restore_epoch() -> None:
    with tempfile.TemporaryDirectory(prefix="vg_v088_health_") as td:
        db_path = Path(td) / "vg.sqlite3"
        bkp_dir = Path(td) / "backups"
        app = create_app(
            db_path=db_path,
            seed_synthetic=True,
            backup_dir=bkp_dir,
            allow_testserver=True,
            coordinator_credential="coord-1234",
            admin_credential="admin-pass-1234",
        )
        tok = app.state.vg["security"].launcher_token
        c = TestClient(app)

        h0 = c.get("/v1/health")
        assert h0.status_code == 200
        assert "no-store" in h0.headers.get("cache-control", "").lower()
        assert "cookie" in h0.headers.get("vary", "").lower()
        b0 = h0.json()
        assert b0["dbMode"] == "SYNTHETIC_ISOLATED"
        assert "mode" not in b0
        assert b0["authenticated"] is False
        assert b0["csrfToken"] is None
        ep0 = b0["workspaceEpoch"]

        # Authenticate & unlock admin
        ex = c.post("/v1/auth/exchange", json={"launcherToken": tok})
        assert ex.status_code == 200
        csrf = ex.json()["csrfToken"]
        ul = c.post("/v1/auth/unlock", headers={"X-VG-CSRF": csrf}, json={"role": "administrator", "credential": "admin-pass-1234"})
        assert ul.status_code == 200

        h1 = c.get("/v1/health")
        assert "no-store" in h1.headers.get("cache-control", "").lower()
        assert h1.json()["authenticated"] is True
        assert h1.json()["sessionRole"] == "administrator"
        assert h1.json()["actorId"] == "administrator-local"
        assert h1.json()["workspaceEpoch"] == ep0

        # Backup + Restore -> workspaceEpoch MUST change to distinguish restored DB
        bkp = c.post("/v1/recovery/backup", headers={"X-VG-CSRF": csrf}, json={})
        assert bkp.status_code == 201
        bkp_info = bkp.json()
        rst = c.post(
            "/v1/recovery/restore",
            headers={"X-VG-CSRF": csrf},
            json={
                "backupPath": bkp_info["backupPath"],
                "expectedSha256": bkp_info["sha256"],
                "confirmOverwriteLiveDb": True,
            },
        )
        assert rst.status_code == 200
        ep_after_restore = c.get("/v1/health").json()["workspaceEpoch"]
        assert ep_after_restore != ep0, f"workspaceEpoch did not change after restore: {ep0} == {ep_after_restore}"

        # Tamil localization endpoint
        assert c.get("/v1/i18n/ta").status_code == 404
        ta = c.get("/v1/locales/ta")
        assert ta.status_code == 200
        assert sum(1 for v in ta.json().values() if isinstance(v, str) and "[VERIFY]" in v) == 25


def test_sec02_hardening() -> None:
    # Invalid configs rejected
    for bad in [0, -1, -0.001, float("nan"), float("inf"), float("-inf")]:
        try:
            SecurityManager(launcher_token_ttl_seconds=bad)
            raise AssertionError(f"Expected ValueError for {bad}")
        except ValueError:
            pass
    for bad_t in [True, False, "300"]:
        try:
            SecurityManager(launcher_token_ttl_seconds=bad_t)  # type: ignore[arg-type]
            raise AssertionError(f"Expected TypeError for {bad_t!r}")
        except TypeError:
            pass

    # Exact >= deadline check
    with patch("backend.security.time.monotonic", return_value=1000.0):
        sec = SecurityManager(launcher_token_ttl_seconds=300)
    with patch("backend.security.time.monotonic", return_value=1300.0):
        try:
            sec.exchange_launcher_token(sec.launcher_token)
            raise AssertionError("Expected 401 at exact deadline elapsed == ttl")
        except Exception as exc:
            assert getattr(exc, "status_code", None) == 401

    # Just before deadline succeeds
    with patch("backend.security.time.monotonic", return_value=1000.0):
        sec2 = SecurityManager(launcher_token_ttl_seconds=300)
    with patch("backend.security.time.monotonic", return_value=1299.999):
        res = sec2.exchange_launcher_token(sec2.launcher_token)
        assert res["role"] == "viewer"

    # Concurrent atomic single-use
    sec3 = SecurityManager(launcher_token_ttl_seconds=300)
    tok = sec3.launcher_token

    def attempt() -> int:
        try:
            sec3.exchange_launcher_token(tok)
            return 200
        except Exception as exc:
            return int(getattr(exc, "status_code", 500))

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        futs = [pool.submit(attempt), pool.submit(attempt)]
        codes = sorted(f.result() for f in futs)
    assert codes == [200, 401], f"Expected [200, 401], got {codes}"
    assert len(sec3.sessions) == 1

    # Library default stays None; the launcher CLI applies the approved 300 s default (D15).
    sec_def = SecurityManager()
    assert sec_def.launcher_token_ttl_seconds is None


def test_launcher_port_zero_and_cli() -> None:
    p = find_available_port(0, "127.0.0.1")
    assert isinstance(p, int) and p > 0
    args = parse_args(["--port", "0", "--demo-profile", "m1-nonpacket-demo", "--launcher-token-ttl-seconds", "300"])
    assert args.port == 0
    assert args.demo_profile == "m1-nonpacket-demo"
    assert args.launcher_token_ttl_seconds == 300.0
    # D15 (7 Dec 2026): the launcher expires the single-use token after 300 s unless told otherwise.
    assert parse_args([]).launcher_token_ttl_seconds == 300.0


def test_c05_provenance_strict_verification() -> None:
    from verify_m1_c05_provenance import c05, rows
    rows.clear()
    c05(False)
    c05(True)
    assert len(rows) == 12 and all(r["status"] == "PASS" for r in rows)
    print("C05_PROVENANCE: 12/12 explicit HTTP controls passed (full and partial)")


if __name__ == "__main__":
    test_health_cache_and_restore_epoch()
    test_sec02_hardening()
    test_launcher_port_zero_and_cli()
    test_c05_provenance_strict_verification()
    print("V088_EXECUTION_CONTROLS: ALL PASSED")
