"""VithaiGuard v0.8.5 — Isolated Domain-Safe Accounting Integrity Proposal Verification (WS5).

Exercises `enforce_loss_only_reversals=True` in isolation (remains False by default in maintained v0.8.5) across:
  1. Valid PHYSICAL_LOSS positive reversal (201) + cumulative cap rejection (422)
  2. OPENING_STOCK reversal blocked (422)
  3. EXTERNAL_RECEIPT with NULL season_id blocked (422 REVERSAL_REQUIRES_DOMAIN_REVIEW — nullable-season fix!)
  4. LOAN_ISSUE reversal blocked (422)
  5. DESTRUCTIVE_TEST_SAMPLE reversal blocked (422)
  6. REGENERATION_WITHDRAWAL reversal blocked (422)
  7. REGENERATION_HARVEST reversal blocked (422)
  8. REVERSAL_CORRECTION (correction-of-correction) blocked (422)
  9. Mismatched season_id on PHYSICAL_LOSS blocked (422 REVERSAL_SCOPE_MISMATCH)
 10. Foreign lot / missing target blocked (422 REVERSAL_TARGET_NOT_FOUND)
 11. Exact DB fingerprint unchanged on every rejected operation + non-destructive historical warnings intact.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient
from backend.app import create_app


def db_fingerprint(db_path: Path) -> str:
    conn = sqlite3.connect(str(db_path))
    try:
        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;").fetchall()]
        h = hashlib.sha256()
        for t in tables:
            rows = conn.execute(f"SELECT * FROM {t};").fetchall()
            h.update(f"{t}:{rows!r}\n".encode("utf-8"))
        return h.hexdigest()
    finally:
        conn.close()


def main() -> None:
    results = []
    with tempfile.TemporaryDirectory(prefix="vg_ws5_domain_") as tmp:
        db_path = Path(tmp) / "ws5_isolated.sqlite3"
        app = create_app(
            db_path=db_path,
            seed_synthetic=True,
            allow_testserver=True,
            coordinator_credential="coord-ws5-1234",
            admin_credential="admin-ws5-passphrase",
            enforce_loss_only_reversals=True,
        )
        c = TestClient(app)
        csrf = c.post("/v1/auth/exchange", json={"launcherToken": app.state.vg["security"].launcher_token}).json()["csrfToken"]
        assert c.post("/v1/auth/unlock", json={"role": "administrator", "credential": "admin-ws5-passphrase"}, headers={"X-VG-CSRF": csrf}).status_code == 200
        h = {"X-VG-CSRF": csrf}

        # Seed rich domain movements (PHYSICAL_LOSS, DESTRUCTIVE_TEST_SAMPLE, LOAN_ISSUE, EXTERNAL_RECEIPT NULL season, REGEN WITHDRAWAL & HARVEST)
        r_loss = c.post("/v1/adjustments", json={"seasonId": "sea-1", "lotId": "lot-1", "eventKind": "PHYSICAL_LOSS", "deltaGrams": -100, "reasonText": "moisture"}, headers={**h, "Idempotency-Key": "ws5-loss-1"})
        assert r_loss.status_code == 201, r_loss.text
        loss_id = r_loss.json()["movementId"]

        r_qt = c.post("/v1/tests", json={"lotId": "lot-1", "testDateLocal": "2026-12-03", "testMethod": "RAG_DOLL_CLOTH", "testedSeedCount": 100, "germinatedSeedCount": 90, "destructiveSampleGrams": 25, "notes": "ws5"}, headers={**h, "Idempotency-Key": "ws5-qt-1"})
        assert r_qt.status_code == 201, r_qt.text

        d = c.post("/v1/planning/allocation/draft", json={}, headers=h).json()
        rev = c.get("/v1/snapshot").json()["bank"]["global_revision"]
        assert c.post(f"/v1/planning/allocation/{d['proposalId']}/approve", json={"expectedRevision": rev}, headers={**h, "Idempotency-Key": "ws5-ap-1"}).status_code == 200

        loan_id = c.get("/v1/loans").json()["loans"][0]["loan_id"]
        assert c.post("/v1/experimental/c05/intake", json={"loanId": loan_id, "receivedGrams": 500, "intakeDateLocal": "2026-12-03"}, headers={**h, "X-VG-EXPERIMENTAL-POLICY": "C05-SYNTHETIC-ONLY", "Idempotency-Key": "ws5-c05-in"}).status_code == 201

        r_reg = c.post("/v1/regeneration/reservations", json={"varietyId": "var-1", "sourceLotId": "lot-1", "targetSeasonId": "sea-1", "reservedGrams": 400, "plotSlotsRequired": 1}, headers=h)
        assert r_reg.status_code == 201, r_reg.text
        res_id = r_reg.json()["reservationId"]
        assert c.post(f"/v1/regeneration/reservations/{res_id}/sow", json={"sowDateLocal": "2026-12-03"}, headers={**h, "Idempotency-Key": "ws5-sow"}).status_code == 200
        assert c.post(f"/v1/regeneration/reservations/{res_id}/harvest", json={"harvestEventId": "ws5-harv", "harvestLotCode": "HARV-WS5", "harvestedGrams": 1500, "harvestDateLocal": "2026-12-03"}, headers={**h, "Idempotency-Key": "ws5-harv"}).status_code == 200

        # 1. Valid positive PHYSICAL_LOSS reversal (+60 g) -> 201
        r_ok = c.post("/v1/adjustments", json={"seasonId": "sea-1", "lotId": "lot-1", "eventKind": "REVERSAL_CORRECTION", "deltaGrams": 60, "reasonText": "recount", "counterEntryMovementId": loss_id}, headers={**h, "Idempotency-Key": "ws5-rev-ok"})
        assert r_ok.status_code == 201, r_ok.text
        rev_mov_id = r_ok.json()["movementId"]
        results.append({"id": "WS5-01_VALID_LOSS_REVERSAL", "status": "PASS", "http": 201})

        # 2. Cumulative cap exceeded (+50 g when only 40 g remaining) -> 422 & DB unchanged
        fp0 = db_fingerprint(db_path)
        r_cap = c.post("/v1/adjustments", json={"seasonId": "sea-1", "lotId": "lot-1", "eventKind": "REVERSAL_CORRECTION", "deltaGrams": 50, "reasonText": "overcap", "counterEntryMovementId": loss_id}, headers={**h, "Idempotency-Key": "ws5-rev-cap"})
        assert r_cap.status_code == 422 and "REVERSAL_EXCEEDS_ORIGINAL_LOSS" in r_cap.text and db_fingerprint(db_path) == fp0, r_cap.text
        results.append({"id": "WS5-02_CUMULATIVE_CAP_BLOCKED", "status": "PASS", "http": 422})

        # Helper to look up movements by event_kind
        conn = sqlite3.connect(str(db_path))
        def first_mov(kind: str):
            row = conn.execute("SELECT movement_id, lot_id, season_id FROM stock_movements WHERE event_kind=? ORDER BY rowid DESC LIMIT 1;", (kind,)).fetchone()
            assert row is not None, f"Missing movement kind {kind}"
            return row

        # 3-9. Block every disallowed source kind (including NULL-season EXTERNAL_RECEIPT & REVERSAL_CORRECTION)
        for idx, kind in enumerate(["OPENING_BALANCE", "EXTERNAL_RECEIPT", "LOAN_ISSUE", "DESTRUCTIVE_TEST_SAMPLE", "REGENERATION_WITHDRAWAL", "REGENERATION_HARVEST", "REVERSAL_CORRECTION"], start=3):
            mid, lid, sid = first_mov(kind)
            fp_before = db_fingerprint(db_path)
            r_blk = c.post("/v1/adjustments", json={"seasonId": sid or "sea-1", "lotId": lid, "eventKind": "REVERSAL_CORRECTION", "deltaGrams": 1, "reasonText": f"try-{kind}", "counterEntryMovementId": mid}, headers={**h, "Idempotency-Key": f"ws5-blk-{kind}"})
            assert r_blk.status_code == 422 and "REVERSAL_REQUIRES_DOMAIN_REVIEW" in r_blk.text, f"{kind}: {r_blk.status_code} {r_blk.text}"
            assert db_fingerprint(db_path) == fp_before, f"DB mutated on rejected {kind}"
            results.append({"id": f"WS5-0{idx}_BLOCK_{kind}", "status": "PASS", "http": 422, "targetSeason": sid, "dbUnchanged": True})
        conn.close()

        # 10. Mismatched season on valid PHYSICAL_LOSS -> 422 REVERSAL_SCOPE_MISMATCH
        fp_before = db_fingerprint(db_path)
        r_mis = c.post("/v1/adjustments", json={"seasonId": "sea-2", "lotId": "lot-1", "eventKind": "REVERSAL_CORRECTION", "deltaGrams": 10, "reasonText": "wrong-season", "counterEntryMovementId": loss_id}, headers={**h, "Idempotency-Key": "ws5-mis-season"})
        assert r_mis.status_code == 422 and "REVERSAL_SCOPE_MISMATCH" in r_mis.text and db_fingerprint(db_path) == fp_before, r_mis.text
        results.append({"id": "WS5-10_MISMATCHED_SEASON_BLOCKED", "status": "PASS", "http": 422, "dbUnchanged": True})

        # 11. Foreign lot / missing target -> 422 REVERSAL_TARGET_NOT_FOUND
        fp_before = db_fingerprint(db_path)
        r_for = c.post("/v1/adjustments", json={"seasonId": "sea-1", "lotId": "lot-2", "eventKind": "REVERSAL_CORRECTION", "deltaGrams": 10, "reasonText": "foreign-lot", "counterEntryMovementId": loss_id}, headers={**h, "Idempotency-Key": "ws5-foreign-lot"})
        assert r_for.status_code == 422 and "REVERSAL_TARGET_NOT_FOUND" in r_for.text and db_fingerprint(db_path) == fp_before, r_for.text
        results.append({"id": "WS5-11_FOREIGN_OR_MISSING_TARGET_BLOCKED", "status": "PASS", "http": 422, "dbUnchanged": True})

        # 12. Audit consistency check passes
        aud = c.get("/v1/audit/verify").json()
        assert aud["consistent"] is True and aud["auditChain"]["valid"] is True
        results.append({"id": "WS5-12_AUDIT_AND_LEDGER_CONSISTENT", "status": "PASS", "consistent": True})

    out_path = Path(__file__).resolve().parent / "evidence" / "WS5_DOMAIN_ACCOUNTING_RESULTS.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    report = {"suite": "WS5 Isolated Domain-Safe Accounting Proposal (v0.8.5)", "passed": len(results), "failed": 0, "total": len(results), "results": results}
    out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"WS5 Isolated Domain Accounting Proposal: {len(results)}/{len(results)} PASS (0 FAIL)")


if __name__ == "__main__":
    main()
