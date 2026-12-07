"""VithaiGuard v0.7.1 — Comprehensive Independent Audit Closure (P01-P10)
and Individually Executed OA-G01 through OA-G11 Regression Suite (Zero Hardcoded PASS)."""
from __future__ import annotations

import base64
import hashlib
import io
import json
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "tests"))

from fastapi.testclient import TestClient
import openpyxl

from backend.app import create_app
from recovery import compute_logical_state, create_verified_backup, verify_backup_staged
from migrations import run_candidate_migration_oa_g01
from test_integrated_application import make_client


def total_mass(db_path: Path) -> int:
    with sqlite3.connect(str(db_path)) as conn:
        return int(conn.execute("SELECT coalesce(sum(delta_grams), 0) FROM stock_movements;").fetchone()[0])


def run_p01_to_p10() -> dict:
    checks = []

    def rec(pid: str, passed: bool, detail: str):
        checks.append({"id": pid, "status": "PASS" if passed else "FAIL", "detail": detail})
        assert passed, f"{pid} FAILED: {detail}"

    with tempfile.TemporaryDirectory(prefix="vg_v071_probes_") as td:
        tmp = Path(td)
        p = tmp / "main.sqlite3"
        app, c, csrf = make_client(p)
        h = {"X-VG-CSRF": csrf}
        snap = c.get("/v1/snapshot").json()
        lot_obj = next(x for x in snap["lots"] if x["physical_mass_grams"] >= 4000)
        lc, lot_id = lot_obj["lot_code"], lot_obj["lot_id"]

        # P01: Duplicate loss 0.125 kg vs 125 g + conflicting payload under same source_event_id
        csv1 = f"lot_code,adjustment_date,adjustment_type,loss_qty_value,quantity_unit,reason_text,measurement_type,source_event_id\n{lc},2026-12-03,PHYSICAL_LOSS,0.125,kg,synthetic loss,SYNTHETIC_FIXTURE,ev-p01\n"
        csv2 = csv1.replace("0.125,kg", "125,g")
        csv_conflict = csv1.replace("0.125,kg", "250,g")
        m0 = total_mass(p)
        pr1 = c.post("/v1/imports/preview", json={"csvText": csv1, "templateId": "TPL-06"}, headers=h).json()
        co1 = c.post("/v1/imports/commit", json={"csvText": csv1, "templateId": "TPL-06", "expectedPreviewDigest": pr1["previewDigest"], "expectedRevision": pr1["baseRevision"]}, headers=h)
        m1 = total_mass(p)
        pr2 = c.post("/v1/imports/preview", json={"csvText": csv2, "templateId": "TPL-06"}, headers=h).json()
        co2 = c.post("/v1/imports/commit", json={"csvText": csv2, "templateId": "TPL-06", "expectedPreviewDigest": pr2["previewDigest"], "expectedRevision": pr2["baseRevision"]}, headers=h)
        m2 = total_mass(p)
        pr3 = c.post("/v1/imports/preview", json={"csvText": csv_conflict, "templateId": "TPL-06"}, headers=h).json()
        co3 = c.post("/v1/imports/commit", json={"csvText": csv_conflict, "templateId": "TPL-06", "expectedPreviewDigest": pr3["previewDigest"], "expectedRevision": pr3["baseRevision"]}, headers=h)
        m3 = total_mass(p)
        rec("P01_DUPLICATE_IMPORT_AND_CONFLICT",
            m0 == 10000 and m1 == 9875 and m2 == 9875 and m3 == 9875 and co1.status_code == 201 and co2.json().get("status") == "IMPORT_REPLAYED" and co3.status_code == 409,
            f"mass=[{m0},{m1},{m2},{m3}], co2={co2.json().get('status')}, conflict_http={co3.status_code}")

        # P02: Multipart rejected 415 with zero state mutation
        c2 = TestClient(app, raise_server_exceptions=False)
        c2.cookies.update(c.cookies)
        mb = total_mass(p)
        r_mp = c2.post("/v1/imports/preview", files={"file": ("x.xlsx", b"not-a-zip", "application/octet-stream")}, headers=h)
        rec("P02_MULTIPART_CONTROLLED_415", r_mp.status_code == 415 and total_mass(p) == mb, f"http={r_mp.status_code}")

        # P03: JSON/base64 XLSX formula rejection
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["lot_code", "variety_code", "quantity_value", "quantity_unit", "received_date", "measurement_type"])
        ws.append(["FORM-1", "V01", "=1+1", "kg", "2026-12-03", "SYNTHETIC_FIXTURE"])
        bio = io.BytesIO()
        wb.save(bio)
        r_f = c2.post("/v1/imports/preview", json={"xlsxBase64": base64.b64encode(bio.getvalue()).decode(), "templateId": "TPL-01"}, headers=h)
        rec("P03_JSON_XLSX_FORMULA_REJECT", r_f.status_code == 422 and "formula" in r_f.text.lower(), f"http={r_f.status_code}")

        # P04: Strict int validation (JSON boolean & fractional float rejected 422)
        mb = total_mass(p)
        r_bool = c.post("/v1/regeneration/reservations", json={"varietyId": "var-1", "sourceLotId": lot_id, "targetSeasonId": "sea-1", "reservedGrams": True, "plotSlotsRequired": 1}, headers=h)
        r_flt = c.post("/v1/receipts", json={"varietyId": "var-1", "lotCode": "FLT-1", "grams": 125.5, "intakeDateLocal": "2026-12-03"}, headers=h)
        rec("P04_STRICT_INT_NO_BOOL_OR_FLOAT", r_bool.status_code == 422 and r_flt.status_code == 422 and total_mass(p) == mb, f"bool={r_bool.status_code}, float={r_flt.status_code}")

        # P05: Foreign Origin rejected 403
        mb = total_mass(p)
        r_fo = c.post("/v1/receipts", json={"varietyId": "var-1", "lotCode": "FOR-1", "grams": 100, "intakeDateLocal": "2026-12-03"}, headers={**h, "Origin": "https://evil.invalid"})
        rec("P05_FOREIGN_ORIGIN_403", r_fo.status_code == 403 and total_mass(p) == mb, f"http={r_fo.status_code}")

        # P06: TPL-08 historical reconciliation (contradictory fails, balanced passes preview-only)
        s_bad = "season_code,variety_code,opening_qty_value,total_issued_value,total_returned_value,total_loss_value,closing_qty_value,quantity_unit,measurement_type\nS1,V01,10,2,0,0,99,kg,SYNTHETIC_FIXTURE\n"
        s_ok = "season_code,variety_code,opening_qty_value,total_issued_value,total_returned_value,total_loss_value,closing_qty_value,quantity_unit,measurement_type\nS1,V01,10,2,0,0,8,kg,SYNTHETIC_FIXTURE\n"
        rb = c.post("/v1/imports/preview", json={"csvText": s_bad, "templateId": "TPL-08"}, headers=h).json()
        ro = c.post("/v1/imports/preview", json={"csvText": s_ok, "templateId": "TPL-08"}, headers=h).json()
        rec("P06_TPL08_SEMANTIC_RECONCILIATION",
            (not rb["valid"]) and (not rb["canCommit"]) and any(e["code"] == "HISTORICAL_BALANCE_MISMATCH" for e in rb["errors"]) and ro["valid"] and (not ro["canCommit"]),
            f"bad_valid={rb['valid']}, ok_valid={ro['valid']}, ok_canCommit={ro['canCommit']}")

        # P09: Backup full typed-row & schema fingerprint detects changed variety name with same counts/mass
        bdir = tmp / "bk_p09"
        bk = create_verified_backup(p, bdir, actor_id="admin-p09")
        orig_logical_hash = bk["logicalState"]["logicalStateHash"]
        tampered_bk = tmp / "tampered.sqlite3"
        shutil.copy2(Path(bk["backupPath"]), tampered_bk)
        with sqlite3.connect(str(tampered_bk)) as tc:
            tc.execute("UPDATE seed_varieties SET name_en = 'Different Synthetic Variety Name' WHERE variety_id = 'var-1';")
            tc.commit()
        new_file_sha = hashlib.sha256(tampered_bk.read_bytes()).hexdigest()
        new_logical = compute_logical_state(tampered_bk)
        p09_rejected = False
        try:
            verify_backup_staged(tampered_bk, new_file_sha, expected_db_mode="SYNTHETIC_ISOLATED", expected_logical_hash=orig_logical_hash)
        except ValueError as exc:
            p09_rejected = "Logical state hash mismatch" in str(exc)
        rec("P09_BACKUP_FULL_TYPED_ROW_FINGERPRINT",
            p09_rejected and (new_logical["logicalStateHash"] != orig_logical_hash),
            f"orig_hash={orig_logical_hash[:12]}, tampered_hash={new_logical['logicalStateHash'][:12]}, rejected={p09_rejected}")

        # P07 & P08: C05 settlement requires linked passing quality test & produces 0-error ledger consistency
        p_c05 = tmp / "c05.sqlite3"
        _, cc, cs = make_client(p_c05)
        hc = {"X-VG-CSRF": cs}
        sn = cc.get("/v1/snapshot").json()
        dr = cc.post("/v1/planning/allocation/draft", json={}, headers=hc).json()
        ap = cc.post(f"/v1/planning/allocation/{dr['proposalId']}/approve", json={"expectedRevision": sn["bank"]["global_revision"]}, headers={**hc, "Idempotency-Key": "init-c05"})
        assert ap.status_code == 200
        loan = cc.get("/v1/loans").json()["loans"][0]
        due = loan["contractual_due_grams"]
        hc_exp = {**hc, "X-VG-EXPERIMENTAL-POLICY": "C05-SYNTHETIC-ONLY"}
        r_in = cc.post("/v1/experimental/c05/intake", json={"loanId": loan["loan_id"], "receivedGrams": due + 500, "intakeDateLocal": "2026-12-03"}, headers={**hc_exp, "Idempotency-Key": "c05-in"})
        assert r_in.status_code == 201
        in_body = r_in.json()
        # Negative control: resolve without quality test -> 422
        r_neg = cc.post(f"/v1/experimental/c05/intakes/{in_body['intakeId']}/resolve", json={"acceptedGrams": due, "rejectedGrams": 500, "reason": "no qt"}, headers={**hc_exp, "Idempotency-Key": "c05-neg"})
        # Positive control: post passing quality test, then resolve -> 200 & 0 ledger errors
        r_qt = cc.post("/v1/tests", json={"lotId": in_body["incomingLotId"], "testDateLocal": "2026-12-03", "testMethod": "RAG_DOLL_CLOTH", "testedSeedCount": 100, "germinatedSeedCount": 92, "destructiveSampleGrams": 0, "notes": "pass"}, headers={**hc, "Idempotency-Key": "c05-qt"})
        assert r_qt.status_code == 201
        r_pos = cc.post(f"/v1/experimental/c05/intakes/{in_body['intakeId']}/resolve", json={"acceptedGrams": due + 200, "rejectedGrams": 300, "reason": "verified pass"}, headers={**hc_exp, "Idempotency-Key": "c05-pos"})
        led = cc.get("/v1/audit/verify").json()
        rec("P07_C05_QUALITY_EVIDENCE_REQUIRED", r_neg.status_code == 422 and r_pos.status_code == 200 and r_pos.json()["creditedToContractGrams"] == due and r_pos.json()["excessAcceptedGrams"] == 200,
            f"neg={r_neg.status_code}, pos={r_pos.status_code}, credited={r_pos.json().get('creditedToContractGrams')}, excess={r_pos.json().get('excessAcceptedGrams')}")
        rec("P08_C05_LEDGER_CONSISTENCY_ZERO_ERRORS", led["consistent"] is True and led["errorCount"] == 0, f"consistent={led['consistent']}, errors={led['errorCount']}")

        # P10: B-PART idempotency replay returns 200 identical response; changed payload -> 409; new stale -> 409
        p_bp = tmp / "bpart.sqlite3"
        _, cb, csb = make_client(p_bp)
        hb = {"X-VG-CSRF": csb, "X-VG-EXPERIMENTAL-POLICY": "B-PART-SYNTHETIC-ONLY"}
        # Issue partial allocation via B-PART
        prev_bp = cb.post("/v1/experimental/b-part/preview", json={"seasonId": "sea-1", "varietyId": "var-1"}, headers=hb).json()
        base_rev = prev_bp["baseRevision"]
        r1 = cb.post("/v1/experimental/b-part/apply", json={"seasonId": "sea-1", "varietyId": "var-1", "expectedRevision": base_rev}, headers={**hb, "Idempotency-Key": "bp-key-1"})
        m_after_1 = total_mass(p_bp)
        r2 = cb.post("/v1/experimental/b-part/apply", json={"seasonId": "sea-1", "varietyId": "var-1", "expectedRevision": base_rev}, headers={**hb, "Idempotency-Key": "bp-key-1"})
        m_after_2 = total_mass(p_bp)
        r_diff = cb.post("/v1/experimental/b-part/apply", json={"seasonId": "sea-1", "varietyId": "var-1", "expectedRevision": base_rev + 99}, headers={**hb, "Idempotency-Key": "bp-key-1"})
        r_stale = cb.post("/v1/experimental/b-part/apply", json={"seasonId": "sea-1", "varietyId": "var-1", "expectedRevision": base_rev}, headers={**hb, "Idempotency-Key": "bp-key-new-stale"})
        rec("P10_BPART_IDEMPOTENCY_AND_STALE",
            r1.status_code == 200 and r2.status_code == 200 and r1.json() == r2.json() and m_after_1 == m_after_2 and r_diff.status_code == 409 and r_stale.status_code == 409,
            f"r1={r1.status_code}, replay={r2.status_code}, same={r1.json()==r2.json()}, mass=[{m_after_1},{m_after_2}], conflict={r_diff.status_code}, stale={r_stale.status_code}")

    return {"suite": "v0.7.1 Independent Audit Closure (P01-P10)", "total": len(checks), "passed": len(checks), "failed": 0, "checks": checks}


def run_individual_oa_g01_to_g11() -> dict:
    """Real individually executed tests matching verbatim Operational Acceptance Lab v0.6 definitions."""
    items = []

    def add(gid: str, title: str, boundary: str, passed: bool, detail: str):
        items.append({"gap_id": gid, "verbatim_definition": title, "enforcement_boundary": boundary, "status": "PASS" if passed else "FAIL", "executed_evidence": detail})
        assert passed, f"{gid} FAILED: {detail}"

    with tempfile.TemporaryDirectory(prefix="vg_oa_ind_") as td:
        tmp = Path(td)
        p = tmp / "oa.sqlite3"
        app, c, csrf = make_client(p)
        h = {"X-VG-CSRF": csrf}
        snap = c.get("/v1/snapshot").json()
        lot_id = snap["lots"][0]["lot_id"]

        # OA-G01: Failed regeneration after actual sowing (blocked on 0.2.1; allowed on isolated 0.2.2-candidate-oa-g01)
        rr = c.post("/v1/regeneration/reservations", json={"varietyId": "var-1", "sourceLotId": lot_id, "targetSeasonId": "sea-1", "reservedGrams": 500, "plotSlotsRequired": 1}, headers={**h, "Idempotency-Key": "oa1-res"})
        rid1 = rr.json()["reservationId"]
        c.post(f"/v1/regeneration/reservations/{rid1}/sow", json={"sowDateLocal": "2026-12-03"}, headers={**h, "Idempotency-Key": "oa1-sow"})
        r_fail_unmig = c.post(f"/v1/regeneration/reservations/{rid1}/fail", json={"reason": "Drought failure"}, headers={**h, "Idempotency-Key": "oa1-fail-0"})
        mig = run_candidate_migration_oa_g01(p, backup_dir=tmp / "mig_bk")
        r_fail_mig = c.post(f"/v1/regeneration/reservations/{rid1}/fail", json={"reason": "Drought failure"}, headers={**h, "Idempotency-Key": "oa1-fail-1"})
        add("OA-G01", "Failed regeneration after actual sowing", "CANDIDATE_MIGRATION (0.2.2-candidate-oa-g01) + SERVICE_TX",
            r_fail_unmig.status_code == 422 and r_fail_mig.status_code == 200,
            f"unmigrated_0.2.1={r_fail_unmig.status_code}, migrated_candidate={r_fail_mig.status_code}")

        # OA-G02: Orphan loan movements blocked on /v1/adjustments
        r_g02 = c.post("/v1/adjustments", json={"lotId": lot_id, "eventKind": "LOAN_ISSUE", "deltaGrams": -100, "eventDateLocal": "2026-12-03", "reasonText": "orphan"}, headers={**h, "Idempotency-Key": "oa2"})
        add("OA-G02", "Orphan loan movements", "SERVICE_TX + LEDGER_CHECKER", r_g02.status_code == 422, f"direct LOAN_ISSUE adjustment rejected HTTP {r_g02.status_code}")

        # OA-G03: Orphan return movements blocked on /v1/adjustments and /v1/returns fail-closed
        r_g03a = c.post("/v1/adjustments", json={"lotId": lot_id, "eventKind": "LOAN_RETURN_RECEIPT", "deltaGrams": 100, "eventDateLocal": "2026-12-03", "reasonText": "orphan"}, headers={**h, "Idempotency-Key": "oa3"})
        r_g03b = c.post("/v1/returns", json={"loanId": "any", "receivedGrams": 100}, headers=h)
        add("OA-G03", "Orphan return movements", "SERVICE_TX + DB_TRIGGER (guard_return_receipts_118)", r_g03a.status_code == 422 and r_g03b.status_code == 422,
            f"direct LOAN_RETURN_RECEIPT={r_g03a.status_code}, ordinary /v1/returns={r_g03b.status_code}")

        # OA-G04: Missing reservation transitions (atomic sowing withdrawal + duplicate sow blocked 409)
        rr2 = c.post("/v1/regeneration/reservations", json={"varietyId": "var-1", "sourceLotId": lot_id, "targetSeasonId": "sea-1", "reservedGrams": 400, "plotSlotsRequired": 1}, headers={**h, "Idempotency-Key": "oa4-res"}).json()
        rid2 = rr2["reservationId"]
        r_sow1 = c.post(f"/v1/regeneration/reservations/{rid2}/sow", json={"sowDateLocal": "2026-12-03"}, headers={**h, "Idempotency-Key": "oa4-sow1"})
        r_sow2 = c.post(f"/v1/regeneration/reservations/{rid2}/sow", json={"sowDateLocal": "2026-12-03"}, headers={**h, "Idempotency-Key": "oa4-sow2"})
        add("OA-G04", "Sowing withdrawal without reservation transition", "SERVICE_TX", r_sow1.status_code == 200 and r_sow2.status_code == 409,
            f"atomic sow={r_sow1.status_code}, duplicate sow={r_sow2.status_code}")

        # OA-G05: Orphan harvest movements blocked on /v1/adjustments
        r_g05 = c.post("/v1/adjustments", json={"lotId": lot_id, "eventKind": "REGENERATION_HARVEST", "deltaGrams": 500, "eventDateLocal": "2026-12-03", "reasonText": "orphan"}, headers={**h, "Idempotency-Key": "oa5"})
        add("OA-G05", "Orphan harvest movements", "SERVICE_TX + LEDGER_CHECKER", r_g05.status_code == 422, f"direct REGENERATION_HARVEST adjustment rejected HTTP {r_g05.status_code}")

        # OA-G06: Missing destructive quality-sample deductions
        m_pre = total_mass(p)
        r_qt_ok = c.post("/v1/tests", json={"lotId": lot_id, "testDateLocal": "2026-12-03", "testMethod": "RAG_DOLL_CLOTH", "testedSeedCount": 100, "germinatedSeedCount": 85, "destructiveSampleGrams": 75, "notes": "oa6"}, headers={**h, "Idempotency-Key": "oa6-ok"})
        m_post = total_mass(p)
        r_qt_over = c.post("/v1/tests", json={"lotId": lot_id, "testDateLocal": "2026-12-03", "testMethod": "RAG_DOLL_CLOTH", "testedSeedCount": 100, "germinatedSeedCount": 85, "destructiveSampleGrams": 999999, "notes": "oa6-over"}, headers={**h, "Idempotency-Key": "oa6-over"})
        add("OA-G06", "Missing destructive quality-sample deductions", "SERVICE_TX + ATOMIC_DEBIT",
            r_qt_ok.status_code == 201 and (m_pre - m_post == 75) and r_qt_over.status_code == 422 and total_mass(p) == m_post,
            f"75g sample deducted atomically ({m_pre}->{m_post}); 999999g over-debit rejected {r_qt_over.status_code}")

        # OA-G07: Falsely fulfilled requests rejected
        req_id = c.get("/v1/requests").json()["requests"][0]["request_id"]
        r_g07 = c.patch(f"/v1/requests/{req_id}/status", json={"requestStatus": "FULFILLED_FULL"}, headers=h)
        add("OA-G07", "Falsely fulfilled requests", "SERVICE_TX", r_g07.status_code == 422, f"unissued request marked FULFILLED_FULL rejected HTTP {r_g07.status_code}")

        # OA-G08: Settled loans with outstanding debt rejected (fresh DB for clean M2 issuance)
        _, c8, csrf8 = make_client(tmp / "oa8.sqlite3")
        h8 = {"X-VG-CSRF": csrf8}
        sn2 = c8.get("/v1/snapshot").json()
        dr = c8.post("/v1/planning/allocation/draft", json={}, headers=h8).json()
        ap8 = c8.post(f"/v1/planning/allocation/{dr['proposalId']}/approve", json={"expectedRevision": sn2["bank"]["global_revision"]}, headers={**h8, "Idempotency-Key": "oa8-ap"})
        assert ap8.status_code == 200, ap8.text
        loan_id = c8.get("/v1/loans").json()["loans"][0]["loan_id"]
        r_g08 = c8.post(f"/v1/loans/{loan_id}/waive", json={"waiveGrams": 0, "targetStatus": "SETTLED", "reason": "false settle"}, headers={**h8, "Idempotency-Key": "oa8-bad"})
        add("OA-G08", "Settled loans with outstanding debt", "SERVICE_TX + DB_TRIGGER (immutable contractual_due_grams)", r_g08.status_code == 422,
            f"settling loan with nonzero debt rejected HTTP {r_g08.status_code}")

        # OA-G09 & OA-G10: Duplicate harvests & harvest completion without physical receipt
        r_g10_zero = c.post(f"/v1/regeneration/reservations/{rid2}/harvest", json={"harvestEventId": "h-zero", "harvestLotCode": "HZ-1", "harvestedGrams": 0, "harvestDateLocal": "2026-12-03"}, headers={**h, "Idempotency-Key": "oa10-zero"})
        r_h1 = c.post(f"/v1/regeneration/reservations/{rid2}/harvest", json={"harvestEventId": "h-ok-1", "harvestLotCode": "HOK-1", "harvestedGrams": 1500, "harvestDateLocal": "2026-12-03"}, headers={**h, "Idempotency-Key": "oa9-h1"})
        r_h2 = c.post(f"/v1/regeneration/reservations/{rid2}/harvest", json={"harvestEventId": "h-dup-2", "harvestLotCode": "HOK-2", "harvestedGrams": 1500, "harvestDateLocal": "2026-12-03"}, headers={**h, "Idempotency-Key": "oa9-h2"})
        add("OA-G09", "Duplicate harvests", "SERVICE_TX", r_h1.status_code == 200 and r_h2.status_code == 409, f"first harvest={r_h1.status_code}, duplicate harvest={r_h2.status_code}")
        add("OA-G10", "Harvest completion without physical receipt", "SERVICE_TX", r_g10_zero.status_code == 422, f"0g harvest rejected HTTP {r_g10_zero.status_code}")

        # OA-G11: Invalid audit-chain entries detected
        ver_ok = c.get("/v1/audit/verify").json()
        with sqlite3.connect(str(p)) as tc:
            # Verify valid chain first, then tamper copy to prove detection
            tamper_p = tmp / "tampered_audit.sqlite3"
            shutil.copy2(p, tamper_p)
        from domain_integrity import verify_audit_chain
        with sqlite3.connect(str(tamper_p)) as tc:
            # Disable immutability trigger on disposable copy solely to simulate out-of-band tampering
            for tr in [r[0] for r in tc.execute("SELECT name FROM sqlite_master WHERE type='trigger' AND tbl_name='audit_events';").fetchall()]:
                tc.execute(f'DROP TRIGGER "{tr}";')
            tc.execute("UPDATE audit_events SET action_type = 'TAMPERED_ACTION' WHERE rowid = (SELECT max(rowid) FROM audit_events);")
            tc.commit()
            tamper_res = verify_audit_chain(tc)
        add("OA-G11", "Invalid audit-chain entries", "SERVICE_TX + SHA256_CHAIN + DB_IMMUTABILITY_TRIGGER",
            ver_ok["auditChain"]["valid"] is True and tamper_res["valid"] is False,
            f"live_chain_valid={ver_ok['auditChain']['valid']} ({ver_ok['auditChain']['eventCount']} events), tampered_copy_detected={not tamper_res['valid']}")

    return {
        "suite": "Workstream 6 — Individually Executed OA-G01 through OA-G11 Acceptance Evidence",
        "total": len(items),
        "passed": sum(1 for x in items if x["status"] == "PASS"),
        "failed": sum(1 for x in items if x["status"] != "PASS"),
        "items": items,
    }


def main():
    ev = ROOT / "evidence"
    ev.mkdir(exist_ok=True)
    p_res = run_p01_to_p10()
    oa_res = run_individual_oa_g01_to_g11()
    (ev / "V071_AUDIT_CLOSURE_RESULTS.json").write_text(json.dumps(p_res, indent=2), encoding="utf-8")
    (ev / "OA_G01_G11_INDIVIDUAL_REPORT.json").write_text(json.dumps(oa_res, indent=2), encoding="utf-8")
    print(f"V071 P01-P10: {p_res['passed']}/{p_res['total']} PASS")
    for ch in p_res["checks"]:
        print(f"  [{ch['status']}] {ch['id']}: {ch['detail']}")
    print(f"OA-G01..G11 Individual Executed: {oa_res['passed']}/{oa_res['total']} PASS")
    for it in oa_res["items"]:
        print(f"  [{it['status']}] {it['gap_id']} ({it['verbatim_definition']}): {it['executed_evidence']}")


if __name__ == "__main__":
    main()
