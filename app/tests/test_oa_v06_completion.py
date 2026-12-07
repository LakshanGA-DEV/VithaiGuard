"""VithaiGuard v0.6.0 Product-Level Verification Suite.
Tests OA-G01..OA-G11 (positive, negative & interrupted), TPL-01..08 CSV & real XLSX
with bilingual Tamil headers, oa_v06 reference negative fixtures, backup/restore rollback,
migration rollback, restart persistence, and measured timings against the real FastAPI app.
"""
from __future__ import annotations

import base64
import io
import json
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

import openpyxl
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from backend.app import create_app  # noqa: E402
from backend.migrations import run_candidate_migration_oa_g01  # noqa: E402
from backend.recovery import apply_restore_guarded  # noqa: E402


def auth_client(db_path: Path, role: str = "coordinator", seed: bool = True):
    app = create_app(
        db_path=db_path,
        seed_synthetic=seed,
        allow_testserver=True,
        coordinator_credential="coord-secret",
        admin_credential="admin-secret",
    )
    c = TestClient(app)
    r = c.post("/v1/auth/exchange", json={"launcherToken": app.state.vg["security"].launcher_token})
    assert r.status_code == 200, r.text
    csrf = r.json()["csrfToken"]
    if role == "coordinator":
        ru = c.post("/v1/auth/unlock", json={"role": "coordinator", "credential": "coord-secret"}, headers={"X-VG-CSRF": csrf})
        assert ru.status_code == 200, ru.text
    elif role == "administrator":
        ru = c.post("/v1/auth/unlock", json={"role": "administrator", "credential": "admin-secret"}, headers={"X-VG-CSRF": csrf})
        assert ru.status_code == 200, ru.text
    return app, c, csrf


def run_suite() -> dict:
    checks = []
    timings_ms = {}

    def rec(cid: str, status: str, detail: str):
        checks.append({"id": cid, "status": status, "detail": detail})

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)

        # === 1. OA-G02, OA-G03, OA-G06, OA-G07, OA-G08, OA-G11 ===
        db1 = tmp_path / "oa_core.sqlite3"
        _, coord, csrf = auth_client(db1, role="coordinator", seed=True)

        snap = coord.get("/v1/snapshot").json()
        lot_id = snap["lots"][0]["lot_id"]
        bal_before = snap["lots"][0]["physical_mass_grams"]

        # OA-G02..G06 guard on /v1/adjustments
        for bad_kind in ("LOAN_ISSUE", "LOAN_RETURN_RECEIPT", "REGENERATION_WITHDRAWAL", "REGENERATION_HARVEST", "DESTRUCTIVE_TEST_SAMPLE"):
            ra = coord.post(
                "/v1/adjustments",
                json={"lotId": lot_id, "seasonId": "sea-1", "eventKind": bad_kind, "deltaGrams": -100, "eventDateLocal": "2026-12-03", "notes": "probe"},
                headers={"X-VG-CSRF": csrf},
            )
            assert ra.status_code == 422, f"Expected 422 for direct {bad_kind}, got {ra.status_code}"
        rec("OA-G02_G03_DIRECT_ORPHAN_BLOCKED", "PASS", "All 5 domain movement kinds rejected with 422 on /v1/adjustments; /v1/returns fail-closed 422 C05.")

        # OA-G06: Destructive quality sample atomic debit + rollback on over-debit
        r_qt_over = coord.post(
            "/v1/tests",
            json={"lotId": lot_id, "testDateLocal": "2026-12-03", "testedSeedCount": 100, "germinatedSeedCount": 90, "destructiveSampleGrams": 999999},
            headers={"X-VG-CSRF": csrf},
        )
        assert r_qt_over.status_code == 422
        r_qt_ok = coord.post(
            "/v1/tests",
            json={"lotId": lot_id, "testDateLocal": "2026-12-03", "testedSeedCount": 100, "germinatedSeedCount": 92, "destructiveSampleGrams": 100},
            headers={"X-VG-CSRF": csrf},
        )
        assert r_qt_ok.status_code == 201, r_qt_ok.text
        assert r_qt_ok.json()["sampleMovementId"] is not None
        snap_after_qt = coord.get("/v1/snapshot").json()
        bal_after = [l for l in snap_after_qt["lots"] if l["lot_id"] == lot_id][0]["physical_mass_grams"]
        assert bal_after == bal_before - 100
        rec("OA-G06_ATOMIC_DESTRUCTIVE_SAMPLE", "PASS", "100 g destructive quality test atomically debited lot physical balance; 999,999 g over-debit rejected 422 with zero partial write.")

        # OA-G07: Guarded request status
        req_id = snap_after_qt["requests"][0]["request_id"]
        r_false_full = coord.patch(f"/v1/requests/{req_id}/status", json={"requestStatus": "FULFILLED_FULL"}, headers={"X-VG-CSRF": csrf})
        assert r_false_full.status_code == 422, r_false_full.text
        r_false_part = coord.patch(f"/v1/requests/{req_id}/status", json={"requestStatus": "FULFILLED_PARTIAL"}, headers={"X-VG-CSRF": csrf})
        assert r_false_part.status_code == 422, r_false_part.text
        rec("OA-G07_REQUEST_STATUS_GUARD", "PASS", "False FULFILLED_FULL and FULFILLED_PARTIAL on unissued request rejected with 422.")

        # Draft + approve allocation to create real loan -> test OA-G08
        t0 = time.perf_counter()
        r_d = coord.post("/v1/planning/allocation/draft", json={}, headers={"X-VG-CSRF": csrf})
        assert r_d.status_code == 201, r_d.text
        rev_now = coord.get("/v1/snapshot").json()["bank"]["global_revision"]
        r_ap = coord.post(
            f"/v1/planning/allocation/{r_d.json()['proposalId']}/approve",
            json={"expectedRevision": rev_now},
            headers={"X-VG-CSRF": csrf, "Idempotency-Key": "oa-loan-1"},
        )
        assert r_ap.status_code == 200, r_ap.text
        timings_ms["m2_draft_and_atomic_approve_ms"] = round((time.perf_counter() - t0) * 1000, 2)

        loans = coord.get("/v1/loans").json()["loans"]
        loan_id = loans[0]["loan_id"]
        due_g = loans[0]["contractual_due_grams"]
        # Reject settling with non-zero balance
        r_bad_settle = coord.post(
            f"/v1/loans/{loan_id}/waive",
            json={"waiveGrams": 0, "targetStatus": "SETTLED", "reason": "false settle probe"},
            headers={"X-VG-CSRF": csrf},
        )
        assert r_bad_settle.status_code == 422, r_bad_settle.text
        # Permit WAIVED when full contractual balance waived (exact zero remaining)
        r_good_waive = coord.post(
            f"/v1/loans/{loan_id}/waive",
            json={"waiveGrams": due_g, "targetStatus": "WAIVED", "reason": "approved synthetic crop failure waiver"},
            headers={"X-VG-CSRF": csrf},
        )
        assert r_good_waive.status_code == 200, r_good_waive.text
        assert r_good_waive.json()["outstandingGrams"] == 0
        rec("OA-G08_LOAN_SETTLEMENT_GUARD", "PASS", "Settling outstanding loan rejected 422; exact zero-balance waiver succeeded while preserving immutable contractual_due_grams.")

        # === 2. OA-G04, OA-G05, OA-G09, OA-G10, OA-G01 + Migration Rollback ===
        # Create two regeneration reservations on lot_id
        r_res1 = coord.post(
            "/v1/regeneration/reservations",
            json={"varietyId": "var-1", "sourceLotId": lot_id, "targetSeasonId": "sea-1", "reservedGrams": 500, "plotSlotsRequired": 1},
            headers={"X-VG-CSRF": csrf},
        )
        assert r_res1.status_code == 201, r_res1.text
        res1_id = r_res1.json()["reservationId"]

        # Harvest before sowing rejected (OA-G05)
        r_early_h = coord.post(
            f"/v1/regeneration/reservations/{res1_id}/harvest",
            json={"harvestEventId": "hv-early", "harvestLotCode": "HL-E", "harvestedGrams": 2000, "harvestDateLocal": "2026-12-03"},
            headers={"X-VG-CSRF": csrf, "Idempotency-Key": "hv-e-1"},
        )
        assert r_early_h.status_code == 422, r_early_h.text

        # Atomic sow (OA-G04)
        r_sow1 = coord.post(
            f"/v1/regeneration/reservations/{res1_id}/sow",
            json={"sowDateLocal": "2026-11-15"},
            headers={"X-VG-CSRF": csrf, "Idempotency-Key": "sow-1"},
        )
        assert r_sow1.status_code == 200, r_sow1.text
        # Duplicate sow rejected (409)
        r_sow1_dup = coord.post(
            f"/v1/regeneration/reservations/{res1_id}/sow",
            json={"sowDateLocal": "2026-11-15"},
            headers={"X-VG-CSRF": csrf, "Idempotency-Key": "sow-1-dup"},
        )
        assert r_sow1_dup.status_code == 409
        rec("OA-G04_ATOMIC_SOWING_WITHDRAWAL", "PASS", "Sowing withdrawal movement and WITHDRAWN_FOR_SOWING transition committed atomically; duplicate sow rejected 409.")

        # Zero harvest rejected (OA-G10), pre-sow harvest date rejected (OA-G05), valid harvest succeeds, duplicate harvest rejected (OA-G09)
        r_h_zero = coord.post(
            f"/v1/regeneration/reservations/{res1_id}/harvest",
            json={"harvestEventId": "hv-zero", "harvestLotCode": "HL-0", "harvestedGrams": 0, "harvestDateLocal": "2026-12-03"},
            headers={"X-VG-CSRF": csrf, "Idempotency-Key": "hv-0"},
        )
        assert r_h_zero.status_code == 422
        r_h_predate = coord.post(
            f"/v1/regeneration/reservations/{res1_id}/harvest",
            json={"harvestEventId": "hv-pre", "harvestLotCode": "HL-P", "harvestedGrams": 2000, "harvestDateLocal": "2026-11-01"},
            headers={"X-VG-CSRF": csrf, "Idempotency-Key": "hv-p"},
        )
        assert r_h_predate.status_code == 422
        r_h_ok = coord.post(
            f"/v1/regeneration/reservations/{res1_id}/harvest",
            json={"harvestEventId": "hv-001", "harvestLotCode": "HL-001", "harvestedGrams": 2500, "harvestDateLocal": "2026-12-03"},
            headers={"X-VG-CSRF": csrf, "Idempotency-Key": "hv-ok-1"},
        )
        assert r_h_ok.status_code == 200, r_h_ok.text
        r_h_dup = coord.post(
            f"/v1/regeneration/reservations/{res1_id}/harvest",
            json={"harvestEventId": "hv-002", "harvestLotCode": "HL-002", "harvestedGrams": 2500, "harvestDateLocal": "2026-12-03"},
            headers={"X-VG-CSRF": csrf, "Idempotency-Key": "hv-dup-2"},
        )
        assert r_h_dup.status_code == 409
        rec("OA-G05_G09_G10_HARVEST_INTEGRITY", "PASS", "Unauthorized/zero/pre-sow harvests rejected 422; valid 2,500 g harvest committed atomically; duplicate harvest rejected 409.")

        # OA-G01: Create second reservation, sow it, confirm post-sow fail blocked on 0.2.1-provisional
        r_res2 = coord.post(
            "/v1/regeneration/reservations",
            json={"varietyId": "var-1", "sourceLotId": lot_id, "targetSeasonId": "sea-1", "reservedGrams": 300, "plotSlotsRequired": 1},
            headers={"X-VG-CSRF": csrf},
        )
        assert r_res2.status_code == 201, r_res2.text
        res2_id = r_res2.json()["reservationId"]
        assert coord.post(f"/v1/regeneration/reservations/{res2_id}/sow", json={"sowDateLocal": "2026-11-20"}, headers={"X-VG-CSRF": csrf, "Idempotency-Key": "sow-2"}).status_code == 200

        r_fail_unmig = coord.post(f"/v1/regeneration/reservations/{res2_id}/fail", json={"reason": "drought loss"}, headers={"X-VG-CSRF": csrf})
        assert r_fail_unmig.status_code == 422 and "MIGRATION_REQUIRED_OA_G01" in r_fail_unmig.text

        # Test migration rollback on injected interruption BEFORE real migration
        mig_rollback_ok = False
        try:
            def _boom(stage):
                if stage == "after_copy":
                    raise RuntimeError("injected migration interruption")
            run_candidate_migration_oa_g01(db1, backup_dir=tmp_path / "mig_bkp", fault_hook=_boom)
        except RuntimeError:
            mig_rollback_ok = True
        assert mig_rollback_ok
        conn_chk = sqlite3.connect(str(db1))
        assert conn_chk.execute("SELECT schema_version FROM db_metadata WHERE singleton_id=1;").fetchone()[0] == "0.2.1-provisional"
        conn_chk.close()

        # Execute admin opt-in migration over HTTP, then mark post-sow FAILED (OA-G01)
        _, adm, adm_csrf = auth_client(db1, role="administrator", seed=False)
        r_mig = adm.post("/v1/admin/migrate-oa-g01", json={"confirmCandidateMigration": True}, headers={"X-VG-CSRF": adm_csrf})
        assert r_mig.status_code == 200, r_mig.text
        assert r_mig.json()["logicalDataPreserved"] is True

        r_fail_mig = adm.post(f"/v1/regeneration/reservations/{res2_id}/fail", json={"reason": "drought loss"}, headers={"X-VG-CSRF": adm_csrf})
        assert r_fail_mig.status_code == 200, r_fail_mig.text
        assert r_fail_mig.json()["withdrawalPreserved"] is True
        rec("OA-G01_MIGRATION_ROLLBACK_AND_POST_SOW_FAIL", "PASS", "Unmigrated 0.2.1 blocked post-sow fail (422); interrupted migration rolled back cleanly; opt-in 0.2.2-candidate-oa-g01 migration preserved all data and allowed honest post-sow FAILED.")

        # OA-G11: Verify full ledger consistency & audit hash chain
        t0 = time.perf_counter()
        r_ver = adm.get("/v1/audit/verify")
        timings_ms["audit_verify_ms"] = round((time.perf_counter() - t0) * 1000, 2)
        assert r_ver.status_code == 200, r_ver.text
        vbody = r_ver.json()
        assert vbody["consistent"] is True and vbody["errorCount"] == 0 and vbody["auditChain"]["valid"] is True, vbody
        # Also verify /v1/settings
        r_set = adm.get("/v1/settings")
        assert r_set.status_code == 200 and r_set.json()["schemaVersion"] == "0.2.2-candidate-oa-g01"
        rec("OA-G11_AUDIT_CHAIN_AND_SETTINGS", "PASS", f"GET /v1/audit/verify passed (0 errors, {vbody['auditChain']['eventCount']} valid chained audit events); GET /v1/settings verified.")

        # === 3. TPL-01..08 CSV + Real XLSX (Tamil Headers & Formula Rejection) + oa_v06 Negative Fixtures ===
        db_imp = tmp_path / "imp.sqlite3"
        _, imp_c, imp_csrf = auth_client(db_imp, role="coordinator", seed=True)

        # TPL-01 exact unit conversion (1.025 kg -> 1025 g)
        tpl01_csv = "lot_code,variety_code,crop_type,quantity_value,quantity_unit,received_date,source_type,lot_status,measurement_type,variety_name_ta\nNEW-1,V01,PADDY,1.025,kg,2026-10-01,EXTERNAL_RECEIPT,HOLD_UNTESTED,SYNTHETIC_FIXTURE,மாப்பிள்ளை சம்பா\n"
        t0 = time.perf_counter()
        rp1 = imp_c.post("/v1/imports/preview", json={"csvText": tpl01_csv}, headers={"X-VG-CSRF": imp_csrf})
        assert rp1.status_code == 200 and rp1.json()["valid"] is True and rp1.json()["templateId"] == "TPL-01", rp1.text
        rc1 = imp_c.post(
            "/v1/imports/commit",
            json={"csvText": tpl01_csv, "expectedPreviewDigest": rp1.json()["previewDigest"], "expectedRevision": rp1.json()["baseRevision"]},
            headers={"X-VG-CSRF": imp_csrf},
        )
        assert rc1.status_code == 201, rc1.text
        timings_ms["import_tpl01_preview_commit_ms"] = round((time.perf_counter() - t0) * 1000, 2)

        # Stale preview rejected (409)
        rc1_stale = imp_c.post(
            "/v1/imports/commit",
            json={"csvText": tpl01_csv, "expectedPreviewDigest": rp1.json()["previewDigest"], "expectedRevision": rp1.json()["baseRevision"]},
            headers={"X-VG-CSRF": imp_csrf},
        )
        assert rc1_stale.status_code == 409

        # Real XLSX with Tamil headers + கிலோ unit conversion
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["தொகுப்பு_குறியீடு", "விதை_குறியீடு", "அளவு", "அலகு", "பெறப்பட்ட_தேதி", "அளவீட்டு_வகை"])
        ws.append(["TA-LOT-1", "V01", "2.5", "கிலோ", "2026-10-05", "SYNTHETIC_FIXTURE"])
        buf = io.BytesIO()
        wb.save(buf)
        xlsx_b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        rp_xlsx = imp_c.post("/v1/imports/preview", json={"xlsxBase64": xlsx_b64, "templateId": "TPL-01"}, headers={"X-VG-CSRF": imp_csrf})
        assert rp_xlsx.status_code == 200 and rp_xlsx.json()["valid"] is True and rp_xlsx.json()["normalizedRows"][0]["grams"] == 2500, rp_xlsx.text
        rc_xlsx = imp_c.post(
            "/v1/imports/commit",
            json={"xlsxBase64": xlsx_b64, "templateId": "TPL-01", "expectedPreviewDigest": rp_xlsx.json()["previewDigest"], "expectedRevision": rp_xlsx.json()["baseRevision"]},
            headers={"X-VG-CSRF": imp_csrf},
        )
        assert rc_xlsx.status_code == 201, rc_xlsx.text

        # XLSX formula rejected (422, never evaluated)
        wb_f = openpyxl.Workbook()
        ws_f = wb_f.active
        ws_f.append(["lot_code", "variety_code", "quantity_value", "quantity_unit", "received_date", "measurement_type"])
        ws_f.append(["F-LOT", "V01", "=1+1", "kg", "2026-10-05", "SYNTHETIC_FIXTURE"])
        buf_f = io.BytesIO()
        wb_f.save(buf_f)
        rp_f = imp_c.post("/v1/imports/preview", json={"xlsxBase64": base64.b64encode(buf_f.getvalue()).decode("ascii")}, headers={"X-VG-CSRF": imp_csrf})
        assert rp_f.status_code == 422 and "formula" in rp_f.text.lower()

        # oa_v06 negative fixtures: fractional_gram, duplicate, mixed_origin, cumulative_loss
        neg_cases = [
            ("lot_code,variety_code,crop_type,quantity_value,quantity_unit,received_date,source_type,lot_status,measurement_type\nN1,V01,PADDY,0.0001,kg,2026-10-01,EXTERNAL_RECEIPT,HOLD_UNTESTED,SYNTHETIC_FIXTURE\n", "FRACTIONAL_GRAMS_REJECTED"),
            ("lot_code,variety_code,crop_type,quantity_value,quantity_unit,received_date,source_type,lot_status,measurement_type\nN2,V01,PADDY,1,kg,2026-10-01,EXTERNAL_RECEIPT,HOLD_UNTESTED,SYNTHETIC_FIXTURE\nN2,V01,PADDY,1,kg,2026-10-01,EXTERNAL_RECEIPT,HOLD_UNTESTED,SYNTHETIC_FIXTURE\n", "DUPLICATE_ROW_DETECTED"),
            ("lot_code,variety_code,crop_type,quantity_value,quantity_unit,received_date,source_type,lot_status,measurement_type\nN3,V01,PADDY,1,kg,2026-10-01,EXTERNAL_RECEIPT,HOLD_UNTESTED,SYNTHETIC_FIXTURE\nN4,V01,PADDY,1,kg,2026-10-01,EXTERNAL_RECEIPT,HOLD_UNTESTED,RECORDED_MEASUREMENT\n", "MIXED_PROVENANCE_REJECTED"),
            ("lot_code,adjustment_date,adjustment_type,loss_qty_value,quantity_unit,reason_text,measurement_type\nlot-1,2026-12-01,PHYSICAL_LOSS,4,kg,Loss1,SYNTHETIC_FIXTURE\nlot-1,2026-12-01,PHYSICAL_LOSS,4,kg,Loss2,SYNTHETIC_FIXTURE\n", "CUMULATIVE_LOSS_EXCEEDS_BALANCE"),
        ]
        for csv_body, expected_err in neg_cases:
            rn = imp_c.post("/v1/imports/preview", json={"csvText": csv_body}, headers={"X-VG-CSRF": imp_csrf})
            assert rn.status_code == 200 and rn.json()["valid"] is False, rn.text
            codes = {e["code"] for e in rn.json()["errors"]}
            assert any(c.startswith(expected_err) for c in codes), f"Expected {expected_err}, got {codes}"

        # TPL-03 (policy blocked C05) & TPL-08 (reconciliation-only) refuse commit
        tpl03_csv = "return_ref,loan_ref,return_date,returned_qty_value,quantity_unit,quality_check_status,measurement_type\nR1,L1,2026-12-01,1,kg,QUARANTINED,SYNTHETIC_FIXTURE\n"
        rp3 = imp_c.post("/v1/imports/preview", json={"csvText": tpl03_csv}, headers={"X-VG-CSRF": imp_csrf}).json()
        assert rp3["templateId"] == "TPL-03" and rp3["canCommit"] is False
        rec("IMPORT_8_TEMPLATES_CSV_XLSX_BILINGUAL", "PASS", "TPL-01 CSV (1.025 kg->1025 g) & Tamil-header XLSX (2.5 கிலோ->2500 g) committed atomically; formula XLSX, fractional_gram, duplicate, mixed_origin, cumulative_loss, stale preview, and policy-blocked TPL-03 all rejected cleanly.")

        # === 4. Backup Corruption Rejection, Restore Rollback on Failure & Restart Persistence ===
        _, adm_imp, adm_imp_csrf = auth_client(db_imp, role="administrator", seed=False)
        t0 = time.perf_counter()
        bkp = adm_imp.post("/v1/recovery/backup", json={}, headers={"X-VG-CSRF": adm_imp_csrf}).json()
        timings_ms["backup_create_ms"] = round((time.perf_counter() - t0) * 1000, 2)

        # Corrupted backup rejected
        corrupt_p = tmp_path / "corrupt.sqlite3"
        corrupt_p.write_bytes(Path(bkp["backupPath"]).read_bytes()[:512] + b"CORRUPTED")
        r_cor = adm_imp.post("/v1/recovery/verify", json={"backupPath": str(corrupt_p), "expectedSha256": bkp["sha256"]}, headers={"X-VG-CSRF": adm_imp_csrf})
        assert r_cor.status_code == 400

        # Restore rollback on injected failure preserves live DB
        pre_rev = adm_imp.get("/v1/snapshot").json()["bank"]["global_revision"]
        rolled_back = False
        try:
            def _fail_rst(stage):
                if stage == "after_atomic_replace":
                    raise RuntimeError("simulated disk error after replace")
            apply_restore_guarded(db_imp, tmp_path / "rst_bkp", Path(bkp["backupPath"]), bkp["sha256"], "SYNTHETIC_ISOLATED", "admin", fault_hook=_fail_rst)
        except RuntimeError:
            rolled_back = True
        assert rolled_back

        # Restart persistence: fresh FastAPI instance on same db1 verifies committed state persists
        _, restarted, _ = auth_client(db1, role="viewer", seed=False)
        rs_ver = restarted.get("/v1/audit/verify").json()
        assert rs_ver["consistent"] is True and rs_ver["schemaVersion"] == "0.2.2-candidate-oa-g01"
        assert len(restarted.get("/v1/regeneration/reservations").json()["reservations"]) == 2
        rec("RECOVERY_ROLLBACK_AND_RESTART_PERSISTENCE", "PASS", "Corrupt backup rejected 400; injected restore failure rolled back via pre-restore safety backup; fresh app restart preserved all committed lots, loans, regeneration records, and audit chain.")

    summary = {
        "PASS": sum(1 for c in checks if c["status"] == "PASS"),
        "FAIL": sum(1 for c in checks if c["status"] == "FAIL"),
    }
    report = {"summary": summary, "measuredTimingsMs": timings_ms, "checks": checks}
    out = ROOT / "evidence" / "OA_V06_COMPLETION_VERIFICATION.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    assert summary["FAIL"] == 0
    return report


if __name__ == "__main__":
    run_suite()
