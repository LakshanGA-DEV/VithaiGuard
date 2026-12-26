"""v0.9.4 audit: one regression test per confirmed bug. Every case failed (or crashed) on v0.9.3."""
from __future__ import annotations

import base64
import datetime
import io
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
for p in (str(ROOT), str(ROOT / "backend")):
    if p not in sys.path:
        sys.path.insert(0, p)

import openpyxl  # noqa: E402
from fastapi import HTTPException  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from security import SecurityManager  # noqa: E402

from backend.app import create_app  # noqa: E402

ADMIN = "audit-admin-pass-1"
LOT_COLUMNS = ["lot_code", "variety_code", "quantity_value", "quantity_unit", "received_date", "measurement_type"]
LOT_HEADER = ",".join(LOT_COLUMNS)
TEST_HEADER = "lot_code,test_date,test_method,sample_size_seeds,germinated_seeds,measurement_type"


class AuditFixes(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        app = create_app(
            db_path=Path(self._tmp.name) / "audit.sqlite3",
            allow_testserver=True,
            demo_profile="m1-nonpacket-demo",
            coordinator_credential="audit-coord-1",
            admin_credential=ADMIN,
        )
        # A server error must show up as a 500 status, exactly as a browser would see it.
        self.c = TestClient(app, raise_server_exceptions=False)
        token = app.state.vg["security"].launcher_token
        self.c.headers["X-VG-CSRF"] = self.c.post("/v1/auth/exchange", json={"launcherToken": token}).json()["csrfToken"]
        self.assertEqual(self.c.post("/v1/auth/unlock", json={"role": "administrator", "credential": ADMIN}).status_code, 200)

    # --- helpers ---
    def lot(self, code: str) -> dict:
        return next(l for l in self.c.get("/v1/snapshot").json()["lots"] if l["lot_code"] == code)

    def record_test(self, lot_id: str = "lot-1", sprouted: int = 90, **extra):
        body = {"lotId": lot_id, "testDateLocal": "2026-12-03", "testedSeedCount": 100, "germinatedSeedCount": sprouted, "destructiveSampleGrams": 0}
        return self.c.post("/v1/tests", json={**body, **extra})

    def receipt(self, **extra):
        return self.c.post("/v1/receipts", json={"varietyId": "var-1", "lotCode": "NEW-1", "grams": 1000, "intakeDateLocal": "2026-12-01", **extra})

    def preview(self, csv: str):
        return self.c.post("/v1/imports/preview", json={"csvText": csv})

    def commit(self, csv: str):
        p = self.preview(csv).json()
        return self.c.post("/v1/imports/commit", json={"csvText": csv, "expectedPreviewDigest": p["previewDigest"], "expectedRevision": p["baseRevision"]})

    def xlsx(self, rows):
        wb = openpyxl.Workbook()
        for r in rows:
            wb.active.append(r)
        buf = io.BytesIO()
        wb.save(buf)
        return self.c.post("/v1/imports/preview", json={"xlsxBase64": base64.b64encode(buf.getvalue()).decode()})

    def codes(self, response) -> set:
        return {e["code"] for e in response.json()["errors"]}

    def assertConsistent(self) -> None:
        self.assertTrue(self.c.get("/v1/audit/verify").json()["consistent"])

    # --- germination tests ---
    def test_failed_germination_test_is_saved_and_blocks_the_lot(self) -> None:
        r = self.record_test(sprouted=20, destructiveSampleGrams=25)
        self.assertEqual((r.status_code, r.json()["verdict"]), (201, "FAILED"))
        lot = self.lot("lot-1")
        self.assertEqual((lot["quality_test_status"], lot["distribution_eligibility"], lot["eligible_unreserved_grams"]), ("FAILED", "QUARANTINED", 0))
        self.assertEqual(lot["physical_mass_grams"], 4975)
        self.assertConsistent()

    def test_older_result_entered_late_does_not_override_newer_one(self) -> None:
        self.record_test(sprouted=20)
        self.assertEqual(self.record_test(sprouted=95, testDateLocal="2026-09-01").json()["lotQualityStatus"], "FAILED")
        self.assertEqual(self.lot("lot-1")["distribution_eligibility"], "QUARANTINED")

    def test_same_day_retests_keep_their_order(self) -> None:
        for sprouted, expected in ((20, "QUARANTINED"), (95, "ELIGIBLE"), (10, "QUARANTINED"), (90, "ELIGIBLE")):
            self.assertEqual(self.record_test(sprouted=sprouted).status_code, 201)
            lot = self.lot("lot-1")
            self.assertEqual(lot["distribution_eligibility"], expected)
            self.assertEqual(lot["eligible_unreserved_grams"], 5000 if expected == "ELIGIBLE" else 0)

    def test_passed_test_does_not_release_a_damaged_lot(self) -> None:
        self.assertEqual(self.commit(f"{LOT_HEADER},lot_status\nBAD-1,V01,1,kg,2026-12-01,SYNTHETIC_FIXTURE,DAMAGED\n").status_code, 201)
        self.record_test(self.lot("BAD-1")["lot_id"], 95)
        self.assertEqual(self.lot("BAD-1")["distribution_eligibility"], "DAMAGED")

    # --- dates and quantities ---
    def test_future_or_impossible_receipt_date_cannot_lock_the_app(self) -> None:
        for day in ("2027-12-01", "2026-02-31"):
            self.assertEqual(self.receipt(intakeDateLocal=day).status_code, 422)
        self.assertEqual(self.c.get("/v1/snapshot").status_code, 200)

    def test_huge_quantities_are_refused_not_crashed(self) -> None:
        for big in (10**9 + 1, 9 * 10**18, 10**30):
            self.assertEqual(self.receipt(grams=big).status_code, 422)
            self.assertEqual(self.c.post("/v1/requests", json={"anonymousGroupCode": "G1", "requestedGrams": big}).status_code, 422)
            self.assertEqual(self.c.post("/v1/reserves", json={"reserveGrams": big}).status_code, 422)

    def test_bad_snapshot_dates_are_refused_not_crashed(self) -> None:
        for day in ("2026-02-31", "2020-01-01"):
            self.assertEqual(self.c.get(f"/v1/snapshot?asOfDate={day}").status_code, 422)

    # --- readable refusals ---
    def test_common_mistakes_get_plain_messages(self) -> None:
        self.assertEqual(self.receipt().status_code, 201)
        self.assertEqual(self.receipt().json()["detail"]["localeKey"], "error.duplicate_lot_code")
        self.assertEqual(self.receipt(lotCode="  ").status_code, 422)
        r = self.c.post("/v1/adjustments", headers={"Idempotency-Key": "k"}, json={"lotId": "lot-1", "eventKind": "PHYSICAL_LOSS", "deltaGrams": -999999})
        self.assertEqual(r.json()["detail"]["localeKey"], "error.not_enough_stock")
        self.assertNotIn("constraint", r.json()["detail"]["message"].lower())

    # --- whole workflow for a new variety ---
    def test_new_variety_can_be_tested_and_shared(self) -> None:
        v = {"varietyId": "var-new", "varietyCode": "NEW", "nameEn": "Mappillai Samba", "nameTa": "மாப்பிள்ளை சம்பா"}
        self.assertEqual(self.c.post("/v1/varieties", json=v).status_code, 201)
        lot_id = self.receipt(varietyId="var-new", grams=5000).json()["lotId"]
        self.record_test(lot_id, 90)
        self.assertEqual(self.lot("NEW-1")["eligible_unreserved_grams"], 5000)
        self.c.post("/v1/requests", json={"varietyId": "var-new", "anonymousGroupCode": "G1", "requestedGrams": 9000})
        # Fails closed, with a clear reason, until an administrator sets the reserve.
        r = self.c.post("/v1/planning/allocation/draft", json={"varietyId": "var-new"})
        self.assertEqual((r.status_code, r.json()["detail"]["localeKey"]), (422, "error.reserve_not_set"))
        self.assertEqual(self.c.post("/v1/reserves", json={"varietyId": "var-new", "reserveGrams": 1000}).status_code, 201)
        r = self.c.post("/v1/planning/allocation/draft", json={"varietyId": "var-new"})
        self.assertEqual((r.status_code, r.json()["result"]["metrics"]["totalRecommendedGrams"]), (201, 4000))
        self.assertConsistent()

    def test_closing_a_partly_filled_request_lets_sharing_continue(self) -> None:
        d = self.c.post("/v1/planning/allocation/draft", json={}).json()
        r = self.c.post(f"/v1/planning/allocation/{d['proposalId']}/approve", headers={"Idempotency-Key": "a"}, json={"expectedRevision": d["result"]["snapshotRevision"]})
        self.assertEqual(r.status_code, 200)
        self.c.post("/v1/requests", json={"anonymousGroupCode": "G9", "requestedGrams": 100})
        r = self.c.post("/v1/planning/allocation/draft", json={})
        self.assertEqual(r.json()["detail"]["localeKey"], "error.partial_request_open")
        for q in self.c.get("/v1/requests").json()["requests"]:
            if q["request_status"] == "FULFILLED_PARTIAL":
                self.assertEqual(self.c.patch(f"/v1/requests/{q['request_id']}/status", json={"requestStatus": "CANCELLED"}).status_code, 200)
        self.assertEqual(self.c.post("/v1/planning/allocation/draft", json={}).status_code, 201)
        self.assertConsistent()

    def test_request_can_be_cancelled_and_reopened_repeatedly(self) -> None:
        for status in ("CANCELLED", "OPEN", "CANCELLED", "OPEN"):
            self.assertEqual(self.c.patch("/v1/requests/req-a/status", json={"requestStatus": status}).status_code, 200)

    # --- sessions ---
    def test_session_lasts_while_in_use_and_ends_when_idle(self) -> None:
        manager = SecurityManager(session_ttl_seconds=100)
        sid = manager.exchange_launcher_token(manager.launcher_token)["sid"]
        with mock.patch("security.time.time") as clock:
            start = manager.sessions[sid]["expires_at"] - 100
            for minute in range(1, 6):
                clock.return_value = start + minute * 90
                manager.require_session(sid, None, ["viewer"], require_csrf=False)
            clock.return_value = start + 5 * 90 + 101
            with self.assertRaises(HTTPException):
                manager.require_session(sid, None, ["viewer"], require_csrf=False)

    # --- history ---
    def test_history_is_newest_first(self) -> None:
        self.receipt()
        self.record_test()
        self.c.post("/v1/requests", json={"anonymousGroupCode": "G1", "requestedGrams": 10})
        self.record_test(sprouted=80)
        for events in (self.c.get("/v1/audit").json()["auditEvents"], self.c.get("/v1/snapshot").json()["auditEvents"]):
            revisions = [e["after_revision"] for e in events]
            self.assertEqual(revisions, sorted(revisions, reverse=True))

    # --- file import ---
    def test_imported_tests_update_the_lot(self) -> None:
        self.assertEqual(self.commit(f"{LOT_HEADER}\nIMP-1,V01,2,kg,2026-12-01,SYNTHETIC_FIXTURE\n").status_code, 201)
        self.assertEqual(self.commit(f"{TEST_HEADER}\nIMP-1,2026-12-02,SAND_TRAY,100,90,SYNTHETIC_FIXTURE\n").status_code, 201)
        self.assertEqual(self.lot("IMP-1")["eligible_unreserved_grams"], 2000)
        self.assertEqual(self.commit(f"{TEST_HEADER},pest_damage_observed\nIMP-1,2026-12-03,SAND_TRAY,100,95,SYNTHETIC_FIXTURE,yes\n").status_code, 201)
        self.assertEqual(self.lot("IMP-1")["distribution_eligibility"], "QUARANTINED")
        self.assertConsistent()

    def test_import_preview_finds_problems_before_saving(self) -> None:
        row = "V01,5,kg,2026-12-01,SYNTHETIC_FIXTURE"
        self.assertIn("LOT_CODE_ALREADY_USED", self.codes(self.preview(f"{LOT_HEADER}\nlot-1,{row}\n")))
        self.assertIn("MISSING_LOT_CODE", self.codes(self.preview(f"{LOT_HEADER}\n,{row}\n")))
        self.assertIn("NO_ROWS", self.codes(self.preview(f"{LOT_HEADER}\n")))
        self.assertIn("INVALID_LOT_STATUS", self.codes(self.preview(f"{LOT_HEADER},lot_status\nA,{row},ELIGIBLE\n")))
        self.assertIn("QUANTITY_TOO_LARGE", self.codes(self.preview(f"{LOT_HEADER}\nA,V01,99999999,kg,2026-12-01,SYNTHETIC_FIXTURE\n")))
        self.assertIn("INVALID_NUMBER:1e999999999", self.codes(self.preview(f"{LOT_HEADER}\nA,V01,1e999999999,kg,2026-12-01,SYNTHETIC_FIXTURE\n")))
        self.assertIn("TEST_BEFORE_INTAKE", self.codes(self.preview(f"{TEST_HEADER}\nlot-1,2020-01-01,SAND_TRAY,100,90,SYNTHETIC_FIXTURE\n")))
        self.assertIn("INVALID_TEST_METHOD", self.codes(self.preview(f"{TEST_HEADER}\nlot-1,2026-12-01,GUESS,100,90,SYNTHETIC_FIXTURE\n")))

    def test_damaged_files_are_refused_not_crashed(self) -> None:
        self.assertEqual(self.preview(f"{LOT_HEADER}\nA,V01,5,kg,2026-12-01,SYNTHETIC_FIXTURE,extra\n").status_code, 422)
        self.assertEqual(self.preview(f'{LOT_HEADER}\n"{"x" * 200000}",V01,5,kg,2026-12-01,SYNTHETIC_FIXTURE\n').status_code, 422)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("a.txt", "x")
        self.assertEqual(self.c.post("/v1/imports/preview", json={"xlsxBase64": base64.b64encode(buf.getvalue()).decode()}).status_code, 422)

    def test_excel_dates_and_friendly_headers_work(self) -> None:
        r = self.xlsx([["Lot Code", "Variety Code", "Quantity Value", "Quantity Unit", "Received Date", "Measurement Type"],
                       ["X1", "V01", 5.0, "kg", datetime.datetime(2026, 12, 1), "SYNTHETIC_FIXTURE"]])
        self.assertEqual((r.json()["valid"], r.json()["normalizedRows"][0]["receivedDate"], r.json()["normalizedRows"][0]["grams"]), (True, "2026-12-01", 5000))

    def test_personal_data_columns_are_refused_in_any_spelling(self) -> None:
        for column in ("Phone Number", "phone-number", "Mobile No", "Aadhaar Number", "Farmer Name"):
            r = self.preview(f"{LOT_HEADER},{column}\nA,V01,5,kg,2026-12-01,SYNTHETIC_FIXTURE,x\n")
            self.assertEqual(r.status_code, 422, column)
            self.assertIn("FORBIDDEN_PII_COLUMN", r.json()["detail"]["message"])


if __name__ == "__main__":
    unittest.main()
