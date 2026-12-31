"""Seed storage check, field match and variety cards, tested through the real HTTP API."""
from __future__ import annotations

import csv
import io
import json
import math
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (str(ROOT), str(ROOT / "backend")):
    if p not in sys.path:
        sys.path.insert(0, p)

from fastapi.testclient import TestClient  # noqa: E402

from backend.app import create_app  # noqa: E402
import seed_care  # noqa: E402

ADMIN = "care-admin-pass-1"
CARD = {
    "varietyId": "var-1", "contributorCode": "FARMER-12", "originPlace": "Natham", "conditions": {"SALT": "PUBLISHED"},
    "durationMinDays": 130, "durationMaxDays": 140, "growingNote": "Direct sowing", "useNote": "Straw for cattle",
    "sourceText": "Biotechnology Reports 2021", "consentToShare": True,
}


class SeedCare(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.db_path = Path(self._tmp.name) / "care.sqlite3"
        app = create_app(db_path=self.db_path, allow_testserver=True, demo_profile="m1-nonpacket-demo",
                         coordinator_credential="care-coord-1", admin_credential=ADMIN)
        self.c = TestClient(app, raise_server_exceptions=False)
        self.c.headers["X-VG-CSRF"] = self.c.post("/v1/auth/exchange", json={"launcherToken": app.state.vg["security"].launcher_token}).json()["csrfToken"]
        self.viewer_refused = self.c.post("/v1/variety-cards", json=CARD).status_code
        self.c.post("/v1/auth/unlock", json={"role": "administrator", "credential": ADMIN})

    def lot(self, code: str, variety: str = "var-1", received: str = "2026-01-10", **extra) -> str:
        r = self.c.post("/v1/receipts", json={"varietyId": variety, "lotCode": code, "grams": 5000, "intakeDateLocal": received, **extra})
        self.assertEqual(r.status_code, 201, r.text)
        return r.json()["lotId"]

    def germ(self, lot: str, day: str, ok: int, n: int = 100, **extra) -> None:
        r = self.c.post("/v1/tests", json={"lotId": lot, "testDateLocal": day, "testedSeedCount": n, "germinatedSeedCount": ok, **extra})
        self.assertEqual(r.status_code, 201, r.text)

    def care(self, lot: str) -> dict:
        return next(x for x in self.c.get("/v1/seed-care/storage").json()["lots"] if x["lotId"] == lot)

    def save(self, **change):
        return self.c.post("/v1/variety-cards", json={**CARD, **change})

    def variety(self, vid: str, crop: str = "PADDY") -> None:
        self.assertEqual(self.c.post("/v1/varieties", json={"varietyId": vid, "varietyCode": vid.upper(), "cropType": crop, "nameEn": vid, "nameTa": "சோதனை"}).status_code, 201)

    # --- Storage check. The demo date is 2026-12-03 and the demo rule is read from the database. ---
    def test_untested_lot(self) -> None:
        self.assertEqual(self.care(self.lot("A"))["actions"], ["TEST_NOW"])

    def test_retest_dates_agree_with_the_ledger_to_the_day(self) -> None:
        with sqlite3.connect(self.db_path) as db:
            days = db.execute("SELECT max_test_age_days FROM conservation_criteria WHERE variety_id='var-1' AND is_active=1").fetchone()[0]
            day = lambda back: db.execute("SELECT date('2026-12-03', ?)", (f"-{back} days",)).fetchone()[0]
            last_ok, too_old, soon, not_yet = day(days), day(days + 1), day(days - 30), day(days - 31)
        for code, tested, action in (("B1", last_ok, ["RETEST_SOON"]), ("B2", too_old, ["RETEST_OVERDUE"]), ("B3", soon, ["RETEST_SOON"]), ("B4", not_yet, [])):
            lot = self.lot(code, received="2025-01-01")
            self.germ(lot, tested, 95)
            self.assertEqual(self.care(lot)["actions"], action, code)
            ledger = next(x for x in self.c.get("/v1/snapshot").json()["lots"] if x["lot_id"] == lot)
            self.assertEqual(ledger["eligible_unreserved_grams"] > 0, action != ["RETEST_OVERDUE"], code)

    def test_fall_is_flagged_only_when_larger_than_chance(self) -> None:
        big, small = self.lot("C1"), self.lot("C2")
        for lot, new in ((big, 85), (small, 92)):
            self.germ(lot, "2026-09-01", 95)
            self.germ(lot, "2026-12-01", new)
        self.assertEqual(self.care(big)["actions"], ["FALLING"])
        self.assertEqual(self.care(big)["previousGerminationPct"], 95.0)
        self.assertEqual(self.care(small)["actions"], [])

    def test_fall_formula_against_hand_calculation(self) -> None:
        # 95/100 then 85/100: pooled 0.9, spread 0.0424, z = 2.357.
        self.assertAlmostEqual(0.10 / math.sqrt(0.9 * 0.1 * 0.02), 2.357, places=3)
        self.assertTrue(seed_care.real_fall(100, 95, 100, 85))
        self.assertFalse(seed_care.real_fall(100, 95, 100, 92))
        self.assertFalse(seed_care.real_fall(100, 85, 100, 95))
        self.assertFalse(seed_care.real_fall(10, 10, 10, 10))
        self.assertTrue(seed_care.real_fall(10, 10, 10, 0))

    def test_other_method_or_same_day_is_not_a_trend(self) -> None:
        lot = self.lot("D")
        self.germ(lot, "2026-09-01", 99, testMethod="SAND_TRAY")
        self.germ(lot, "2026-12-01", 99)
        self.germ(lot, "2026-12-01", 80)
        self.assertIsNone(self.care(lot)["previousGerminationPct"])
        self.assertEqual(self.care(lot)["actions"], [])

    def test_below_minimum(self) -> None:
        lot = self.lot("E")
        self.germ(lot, "2026-12-01", 40)
        self.assertEqual(self.care(lot)["actions"], ["BELOW_MINIMUM"])

    def test_moisture_limit_is_inclusive_and_only_for_paddy(self) -> None:
        self.variety("ragi", "FINGER_MILLET")
        for code, variety, pct, action in (("F1", "var-1", 13.0, []), ("F2", "var-1", 13.1, ["DRY_SEED"]), ("F3", "ragi", 20, [])):
            lot = self.lot(code, variety)
            self.germ(lot, "2026-12-01", 95, moisturePct=pct)
            self.assertEqual(self.care(lot)["actions"], action, code)
        self.assertIsNone(self.care(lot)["moistureLimitPct"])
        self.assertEqual(seed_care.moisture_limit("PADDY", "HERMETIC_BAG"), 8.0)
        for bad in (0, -1, 40.1, "damp", True, float("nan"), float("inf")):
            body = {"lotId": lot, "testDateLocal": "2026-12-01", "testedSeedCount": 100, "germinatedSeedCount": 95, "moisturePct": bad}
            r = self.c.post("/v1/tests", content=json.dumps(body), headers={"Content-Type": "application/json"})
            self.assertEqual(r.status_code, 422, bad)

    def test_a_dried_lot_is_cleared_by_the_new_reading(self) -> None:
        lot = self.lot("G")
        self.germ(lot, "2026-11-20", 95, moisturePct=15)
        self.germ(lot, "2026-11-25", 95)
        self.assertEqual(self.care(lot)["actions"], ["DRY_SEED"])
        self.germ(lot, "2026-12-01", 95, moisturePct=12)
        self.assertEqual(self.care(lot)["actions"], [])

    def test_best_before(self) -> None:
        lot = self.lot("H", expiryDateLocal="2026-12-03")
        self.germ(lot, "2026-12-01", 95)
        self.assertEqual(self.care(lot)["actions"], ["BEST_BEFORE_PASSED"])

    # --- Variety cards ---
    def test_only_a_coordinator_or_administrator_can_save(self) -> None:
        self.assertEqual(self.viewer_refused, 403)
        self.assertEqual(self.c.post("/v1/variety-cards", json=CARD, headers={"X-VG-CSRF": "wrong"}).status_code, 403)

    def test_reading_creates_nothing(self) -> None:
        self.assertEqual(self.c.get("/v1/variety-cards").json()["cards"], [])
        self.c.get("/v1/field-match?conditions=SALT")
        self.c.get("/v1/exports/variety-cards.csv")
        with sqlite3.connect(self.db_path) as db:
            self.assertIsNone(db.execute("SELECT 1 FROM sqlite_master WHERE name='variety_cards'").fetchone())

    def test_versions_are_kept_and_cannot_be_changed(self) -> None:
        before = self.c.get("/v1/snapshot").json()
        self.assertEqual(self.save().json()["version"], 1)
        self.assertEqual(self.save(useNote="Rice for festivals").json()["version"], 2)
        cards = self.c.get("/v1/variety-cards").json()["cards"]
        self.assertEqual([(c["version"], c["useNote"], c["missing"]) for c in cards], [(2, "Rice for festivals", [])])
        with sqlite3.connect(self.db_path) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM variety_cards").fetchone()[0], 2)
            for sql in ("UPDATE variety_cards SET consent_to_share=0", "DELETE FROM variety_cards"):
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute(sql)
        after = self.c.get("/v1/snapshot").json()
        self.assertEqual((before["lots"], before["bank"], before["reserves"]), (after["lots"], after["bank"], after["reserves"]))
        audit = self.c.get("/v1/audit/verify").json()
        self.assertTrue(audit["consistent"], audit)
        self.assertEqual([e["action_type"] for e in after["auditEvents"][:2]], ["VARIETY_CARD_SAVED"] * 2)

    def test_a_card_does_not_cancel_an_open_sharing_proposal(self) -> None:
        self.c.post("/v1/requests", json={"anonymousGroupCode": "G-1", "requestedGrams": 100})
        draft = self.c.post("/v1/planning/allocation/draft", json={}).json()
        rev = self.c.get("/v1/snapshot").json()["bank"]["global_revision"]
        self.assertEqual(self.save().status_code, 201)
        r = self.c.post(f"/v1/planning/allocation/{draft['proposalId']}/approve", json={"expectedRevision": rev}, headers={"Idempotency-Key": "care-1"})
        self.assertEqual(r.status_code, 200, r.text)

    def test_bad_cards_are_refused(self) -> None:
        for change, status, code in (
            ({"contributorCode": "Murugan"}, 422, "CARD_CODE_NOT_NAME"),
            ({"contributorCode": "Murugan K 12"}, 422, "CARD_CODE_NOT_NAME"),
            ({"sourceText": "  "}, 422, "CARD_SOURCE_NEEDED"),
            ({"conditions": {"SALT": "MAYBE"}}, 422, "CARD_INVALID"),
            ({"conditions": {"WIND": "PUBLISHED"}}, 422, "CARD_INVALID"),
            ({"durationMinDays": 140, "durationMaxDays": 130}, 422, "CARD_INVALID"),
            ({"durationMaxDays": None}, 422, "CARD_INVALID"),
            ({"growingNote": "x" * 1001}, 422, "CARD_INVALID"),
            ({"varietyId": "nope"}, 404, "VARIETY_NOT_FOUND"),
        ):
            r = self.save(**change)
            self.assertEqual((r.status_code, r.json()["detail"]["errorCode"]), (status, code), change)
        for broken in ("a\x00b", "\ud800", "x\x1b[2J"):
            for field in ("growingNote", "sourceText", "varietyId"):
                r = self.c.post("/v1/variety-cards", content=json.dumps({**CARD, field: broken}), headers={"Content-Type": "application/json"})
                self.assertEqual(r.status_code, 422, (field, broken.encode("ascii", "backslashreplace")))
        self.assertEqual(self.c.post("/v1/variety-cards", json={"varietyId": "var-1"}).status_code, 422)
        self.assertEqual(self.save(consentToShare="yes").status_code, 422)
        self.assertEqual(self.c.get("/v1/variety-cards").json()["cards"], [])

    def test_export_holds_only_agreed_cards_and_no_formulas(self) -> None:
        self.variety("var-x")
        self.save(growingNote="=1+1")
        self.save(varietyId="var-x", consentToShare=False)
        rows = list(csv.DictReader(io.StringIO(self.c.get("/v1/exports/variety-cards.csv").text)))
        self.assertEqual([(r["variety_id"], r["growing_note"]) for r in rows], [("var-1", "'=1+1")])
        self.save(consentToShare=False)  # agreement taken back
        self.assertEqual(len(self.c.get("/v1/exports/variety-cards.csv").text.splitlines()), 1)

    def test_backup_and_restore_keep_the_cards(self) -> None:
        self.save()
        backup = self.c.post("/v1/recovery/backup", json={}).json()
        self.save(useNote="Later")
        r = self.c.post("/v1/recovery/restore", json={"backupPath": backup["backupPath"], "expectedSha256": backup["sha256"], "confirmOverwriteLiveDb": True})
        self.assertEqual(r.status_code, 200, r.text)
        with sqlite3.connect(self.db_path) as db:
            self.assertEqual([json.loads(x[0])["useNote"] for x in db.execute("SELECT payload_json FROM variety_cards")], [CARD["useNote"]])

    def test_the_optional_schema_update_keeps_the_cards(self) -> None:
        self.save()
        r = self.c.post("/v1/admin/migrate-oa-g01", json={"confirmCandidateMigration": True})
        if r.status_code == 200:  # needs its own policy approval; run the migration directly when the route is closed
            self.assertTrue(r.json()["logicalDataPreserved"])
        else:
            from migrations import run_candidate_migration_oa_g01
            self.assertTrue(run_candidate_migration_oa_g01(self.db_path, backup_dir=Path(self._tmp.name) / "b")["logicalDataPreserved"])
        with sqlite3.connect(self.db_path) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM variety_cards").fetchone()[0], 1)
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("DELETE FROM variety_cards")

    # --- Field match ---
    def match(self, query: str) -> dict:
        r = self.c.get(f"/v1/field-match?{query}")
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def test_match_never_guesses(self) -> None:
        self.variety("var-x")
        self.save()
        self.assertEqual(self.match("conditions=DROUGHT")["matches"], [])
        found = self.match("conditions=SALT,FLOOD")
        self.assertEqual([(m["varietyId"], m["met"], m["notRecorded"]) for m in found["matches"]], [("var-1", {"SALT": "PUBLISHED"}, ["FLOOD"])])
        self.assertIn("var-x", found["withoutCard"])

    def test_match_respects_crop_time(self) -> None:
        self.save()
        self.assertEqual(len(self.match("conditions=SALT&maxDays=140")["matches"]), 1)
        self.assertEqual(self.match("conditions=SALT&maxDays=139")["matches"], [])
        self.save(durationMinDays=None, durationMaxDays=None)
        self.assertIsNone(self.match("conditions=SALT&maxDays=100")["matches"][0]["fitsTime"])

    def test_match_amount_keeps_the_reserve_and_better_fits_come_first(self) -> None:
        self.variety("a-new")
        self.save()
        self.save(varietyId="a-new", conditions={"SALT": "FIELD_TRIAL"})
        snap = self.c.get("/v1/snapshot").json()
        usable = sum(x["eligible_unreserved_grams"] for x in snap["lots"] if x["variety_id"] == "var-1")
        kept = next(x["reserve_grams"] for x in snap["reserves"] if x["variety_id"] == "var-1" and x["is_active"])
        found = self.match("conditions=SALT")["matches"]
        self.assertEqual([(m["varietyId"], m["availableGrams"]) for m in found], [("var-1", max(0, usable - kept)), ("a-new", None)])
        self.save(varietyId="a-new", conditions={"SALT": "FIELD_TRIAL", "FLOOD": "FIELD_TRIAL"})
        self.assertEqual(self.match("conditions=SALT,FLOOD")["matches"][0]["varietyId"], "a-new")

    def test_match_needs_a_known_condition(self) -> None:
        for q in ("", "conditions=", "conditions=WIND", "conditions=SALT&maxDays=0"):
            self.assertEqual(self.c.get(f"/v1/field-match?{q}").status_code, 422, q)

    def test_every_code_has_words_in_both_languages(self) -> None:
        actions = {"BEST_BEFORE_PASSED", "TEST_NOW", "PEST_DAMAGE", "BELOW_MINIMUM", "FALLING", "RETEST_OVERDUE", "RETEST_SOON", "DRY_SEED"}
        source = (ROOT / "backend/seed_care.py").read_text(encoding="utf-8")
        import re
        self.assertEqual(set(re.findall(r'actions\.append\("(\w+)"\)', source)), actions)
        keys = [f"care.action.{a}" for a in actions] + [f"care.condition.{c}" for c in seed_care.CONDITIONS] + [f"care.evidence.{e}" for e in seed_care.EVIDENCE]
        for lang in ("en", "ta"):
            words = json.loads((ROOT / f"localization/{lang}.json").read_text(encoding="utf-8"))
            self.assertEqual([k for k in keys if k not in words], [], lang)


if __name__ == "__main__":
    unittest.main()
