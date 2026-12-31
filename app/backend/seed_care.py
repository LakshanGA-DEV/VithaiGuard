"""Three problems beside fair sharing: seed dying in storage, choosing seed for a difficult field,
and knowledge about a variety being lost.

  - Storage check: read-only. Uses the germination and moisture results already in the ledger.
  - Variety cards: what farmers know about a variety, saved in one extra append-only table.
  - Field match: reads the cards and the current stock. It never guesses: no card means no match.

Nothing here changes stock, reserves, loans or the M1-M4 engine.
"""
from __future__ import annotations

import csv
import io
import json
import math
import secrets
import sqlite3
import unicodedata
from datetime import date, datetime, timedelta, timezone
from fractions import Fraction
from typing import Any, Callable, Dict, List, Optional

from fastapi import Cookie, FastAPI, Header, Query
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, StrictBool, StrictInt

from import_export import sanitize_csv_cell
from ledger_bridge import Actor, append_audit, transaction

# Indian Minimum Seed Certification Standards (2013), paddy: at most 13% moisture in ordinary
# containers and 8% in vapour-proof ones. Other crops are shown without a limit.
PADDY_MOISTURE_LIMIT = 13.0
PADDY_MOISTURE_LIMIT_SEALED = 8.0
RETEST_SOON_DAYS = 30
# One-sided 5% point of the normal distribution: a smaller fall may be chance in the seeds picked.
FALL_Z = 1.645

CONDITIONS = ("FLOOD", "DROUGHT", "SALT", "PEST_DISEASE")
EVIDENCE = ("FARMER_EXPERIENCE", "PUBLISHED", "FIELD_TRIAL")
CARD_DETAILS = ("contributorCode", "originPlace", "conditions", "durationDays", "growingNote", "useNote", "sourceText")

CARD_TABLE = """
CREATE TABLE IF NOT EXISTS variety_cards (
    card_id TEXT NOT NULL PRIMARY KEY,
    seed_bank_id TEXT NOT NULL REFERENCES seed_banks(seed_bank_id) ON DELETE RESTRICT,
    variety_id TEXT NOT NULL REFERENCES seed_varieties(variety_id) ON DELETE RESTRICT,
    card_version INTEGER NOT NULL CHECK (card_version >= 1),
    payload_json TEXT NOT NULL,
    consent_to_share INTEGER NOT NULL CHECK (consent_to_share IN (0, 1)),
    recorded_by TEXT NOT NULL,
    created_at_utc TEXT NOT NULL,
    UNIQUE (seed_bank_id, variety_id, card_version)
);
"""
CARD_GUARDS = (
    "CREATE TRIGGER IF NOT EXISTS trg_variety_cards_no_update BEFORE UPDATE ON variety_cards "
    "BEGIN SELECT RAISE(ABORT, 'variety_cards is append-only'); END;",
    "CREATE TRIGGER IF NOT EXISTS trg_variety_cards_no_delete BEFORE DELETE ON variety_cards "
    "BEGIN SELECT RAISE(ABORT, 'variety_cards is append-only'); END;",
)


class VarietyCardRequest(BaseModel):
    varietyId: str
    contributorCode: str = ""
    originPlace: str = ""
    conditions: Dict[str, str] = {}
    durationMinDays: Optional[StrictInt] = None
    durationMaxDays: Optional[StrictInt] = None
    growingNote: str = ""
    useNote: str = ""
    sourceText: str = ""
    consentToShare: StrictBool = False


def real_fall(old_n: int, old_ok: int, new_n: int, new_ok: int) -> bool:
    """True when germination fell by more than chance alone would usually explain (two-proportion z test)."""
    drop = old_ok / old_n - new_ok / new_n
    pooled = (old_ok + new_ok) / (old_n + new_n)
    spread = math.sqrt(pooled * (1 - pooled) * (1 / old_n + 1 / new_n))
    return drop > 0 and spread > 0 and drop / spread >= FALL_Z


def moisture_limit(crop_type: str, storage_type: str) -> Optional[float]:
    if crop_type.upper() != "PADDY":
        return None
    return PADDY_MOISTURE_LIMIT_SEALED if storage_type == "HERMETIC_BAG" else PADDY_MOISTURE_LIMIT


def storage_check(db: sqlite3.Connection, bank_id: str, today: str) -> List[Dict[str, Any]]:
    storage_type = db.execute("SELECT storage_type FROM seed_banks WHERE seed_bank_id=?;", (bank_id,)).fetchone()[0]
    out = []
    lots = db.execute(
        """SELECT b.lot_id, b.lot_code, b.variety_id, b.physical_mass_grams, b.expiry_date_local,
                  v.crop_type, c.max_test_age_days, c.min_germination_ratio
           FROM v_lot_physical_balances b
           JOIN seed_varieties v ON v.variety_id=b.variety_id
           LEFT JOIN conservation_criteria c ON c.variety_id=b.variety_id AND c.seed_bank_id=b.seed_bank_id AND c.is_active=1
           WHERE b.seed_bank_id=? AND b.physical_mass_grams>0 ORDER BY b.lot_code, b.lot_id;""",
        (bank_id,),
    ).fetchall()
    for lot in lots:
        # The same "newest test" order as the ledger view.
        tests = [dict(r) for r in db.execute(
            """SELECT test_date_local, test_method, tested_seed_count, germinated_seed_count, moisture_pct, pest_damage_observed
               FROM quality_tests WHERE lot_id=? AND test_date_local<=?
               ORDER BY test_date_local DESC, created_at_utc DESC, test_id DESC;""",
            (lot["lot_id"], today),
        ).fetchall()]
        limit = moisture_limit(lot["crop_type"], storage_type)
        row: Dict[str, Any] = {
            "lotId": lot["lot_id"], "lotCode": lot["lot_code"], "varietyId": lot["variety_id"],
            "grams": int(lot["physical_mass_grams"]), "moistureLimitPct": limit,
            "moisturePct": None, "moistureDate": None, "germinationPct": None, "previousGerminationPct": None,
            "lastTestDate": None, "retestBy": None,
        }
        actions: List[str] = []
        if lot["expiry_date_local"] and lot["expiry_date_local"] <= today:
            actions.append("BEST_BEFORE_PASSED")
        if not tests:
            actions.append("TEST_NOW")
        else:
            new = tests[0]
            n, ok = new["tested_seed_count"], new["germinated_seed_count"]
            row["lastTestDate"] = new["test_date_local"]
            row["germinationPct"] = round(100 * ok / n, 1)
            if new["pest_damage_observed"]:
                actions.append("PEST_DAMAGE")
            if lot["min_germination_ratio"] is not None and Fraction(ok, n) < Fraction(str(lot["min_germination_ratio"])):
                actions.append("BELOW_MINIMUM")
            # Only an earlier day and the same method are comparable.
            old = next((x for x in tests[1:] if x["test_date_local"] < new["test_date_local"] and x["test_method"] == new["test_method"]), None)
            if old:
                row["previousGerminationPct"] = round(100 * old["germinated_seed_count"] / old["tested_seed_count"], 1)
                if real_fall(old["tested_seed_count"], old["germinated_seed_count"], n, ok):
                    actions.append("FALLING")
            if lot["max_test_age_days"] is not None:
                last_valid = date.fromisoformat(new["test_date_local"]) + timedelta(days=int(lot["max_test_age_days"]))
                row["retestBy"] = last_valid.isoformat()
                left = (last_valid - date.fromisoformat(today)).days
                if left < 0:
                    actions.append("RETEST_OVERDUE")
                elif left <= RETEST_SOON_DAYS:
                    actions.append("RETEST_SOON")
            wet = next((x for x in tests if x["moisture_pct"] is not None), None)
            if wet:
                row["moisturePct"], row["moistureDate"] = wet["moisture_pct"], wet["test_date_local"]
                if limit is not None and wet["moisture_pct"] > limit:
                    actions.append("DRY_SEED")
        row["actions"] = actions
        out.append(row)
    return out


def _clean(text: str) -> str:
    return unicodedata.normalize("NFC", text.strip())


def _is_plain(text: str) -> bool:
    """No hidden control characters or broken Unicode, which the database or the export could not carry."""
    return all(ch in "\n\r\t" or unicodedata.category(ch) not in ("Cc", "Cs") for ch in text)


def _missing(card: Dict[str, Any]) -> List[str]:
    filled = {**card, "durationDays": card["durationMinDays"]}
    return [k for k in CARD_DETAILS if not filled[k]]


def latest_cards(db: sqlite3.Connection, bank_id: str) -> Dict[str, Dict[str, Any]]:
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='variety_cards';").fetchone():
        return {}  # reading never creates the table
    cards: Dict[str, Dict[str, Any]] = {}
    for r in db.execute("SELECT * FROM variety_cards WHERE seed_bank_id=? ORDER BY variety_id, card_version;", (bank_id,)):
        card = json.loads(r["payload_json"])
        cards[r["variety_id"]] = {
            **card, "varietyId": r["variety_id"], "version": r["card_version"],
            "consentToShare": bool(r["consent_to_share"]), "savedAtUtc": r["created_at_utc"], "missing": _missing(card),
        }
    return cards


def field_match(db: sqlite3.Connection, bank_id: str, wanted: List[str], max_days: Optional[int]) -> Dict[str, Any]:
    cards = latest_cards(db, bank_id)
    varieties = db.execute("SELECT * FROM seed_varieties WHERE seed_bank_id=? AND is_archived=0 ORDER BY name_en;", (bank_id,)).fetchall()
    usable = dict(db.execute(
        "SELECT variety_id, SUM(eligible_unreserved_grams) FROM v_lot_physical_balances WHERE seed_bank_id=? GROUP BY variety_id;", (bank_id,)
    ).fetchall())
    reserve = dict(db.execute(
        """SELECT r.variety_id, r.reserve_grams FROM reserve_policies r JOIN agricultural_seasons s ON s.season_id=r.season_id
           WHERE r.seed_bank_id=? AND r.is_active=1 AND s.season_status='ACTIVE'
             AND vg_as_of() BETWEEN s.local_start_date AND s.local_end_date;""", (bank_id,)
    ).fetchall())
    matches, no_card = [], []
    for v in varieties:
        vid = v["variety_id"]
        card = cards.get(vid)
        if card is None:
            no_card.append(vid)
            continue
        known = card["conditions"]
        met = [c for c in wanted if c in known]
        if not met:
            continue
        longest = card["durationMaxDays"]
        fits_time = None if max_days is None or longest is None else longest <= max_days
        if fits_time is False:
            continue
        # Without a reserve the bank cannot share this variety yet, so no amount is promised.
        available = None if vid not in reserve else max(0, int(usable.get(vid) or 0) - int(reserve[vid]))
        matches.append({
            "varietyId": vid, "met": {c: known[c] for c in met}, "notRecorded": [c for c in wanted if c not in known],
            "durationMinDays": card["durationMinDays"], "durationMaxDays": longest, "fitsTime": fits_time,
            "availableGrams": available, "sourceText": card["sourceText"], "growingNote": card["growingNote"],
        })
    # Covers most of the field's problems first, then seed that is in stock, then the name order from above.
    matches.sort(key=lambda m: (len(m["notRecorded"]), 0 if m["availableGrams"] else 1))
    return {"conditions": wanted, "maxDays": max_days, "matches": matches, "withoutCard": no_card}


def register_seed_care_routes(
    app: FastAPI,
    *,
    sec: Any,
    state: Dict[str, Any],
    connect: Callable[..., sqlite3.Connection],
    err_resp: Callable[..., Any],
) -> None:
    readers = ["viewer", "coordinator", "administrator"]

    def bad(message: str, field: str) -> Exception:
        return err_resp(422, "CARD_INVALID", message, details=field)

    def read(session: Optional[str], fn: Callable[[sqlite3.Connection], Any]) -> Any:
        sec.require_session(session, None, readers, require_csrf=False)
        db = connect()
        try:
            return fn(db)
        finally:
            db.close()

    @app.get("/v1/seed-care/storage")
    def get_storage_check(vg_session: Optional[str] = Cookie(default=None)) -> Dict[str, Any]:
        today = state["decision_date"]
        return read(vg_session, lambda db: {"asOfDateLocal": today, "lots": storage_check(db, state["bank_id"], today)})

    @app.get("/v1/variety-cards")
    def list_variety_cards(vg_session: Optional[str] = Cookie(default=None)) -> Dict[str, Any]:
        return read(vg_session, lambda db: {"cards": list(latest_cards(db, state["bank_id"]).values()), "detailCount": len(CARD_DETAILS)})

    @app.get("/v1/field-match")
    def get_field_match(
        conditions: str = Query(default=""),
        maxDays: Optional[int] = Query(default=None, ge=1, le=400),
        vg_session: Optional[str] = Cookie(default=None),
    ) -> Dict[str, Any]:
        sec.require_session(vg_session, None, readers, require_csrf=False)
        wanted = list(dict.fromkeys(c for c in conditions.split(",") if c))
        if not wanted or any(c not in CONDITIONS for c in wanted):
            raise err_resp(422, "FIELD_CONDITION_NEEDED", "Choose at least one field problem.")
        return read(vg_session, lambda db: field_match(db, state["bank_id"], wanted, maxDays))

    @app.post("/v1/variety-cards", status_code=201)
    def save_variety_card(
        payload: VarietyCardRequest,
        vg_session: Optional[str] = Cookie(default=None),
        x_vg_csrf: Optional[str] = Header(default=None, alias="X-VG-CSRF"),
    ) -> Dict[str, Any]:
        sess = sec.require_session(vg_session, x_vg_csrf, ["coordinator", "administrator"])
        card: Dict[str, Any] = {
            k: _clean(getattr(payload, k)) for k in ("contributorCode", "originPlace", "growingNote", "useNote", "sourceText")
        }
        for key, limit in (("contributorCode", 40), ("originPlace", 80), ("growingNote", 1000), ("useNote", 1000), ("sourceText", 300)):
            if len(card[key]) > limit or not _is_plain(card[key]):
                raise bad(f"{key} is too long or has characters that cannot be saved.", key)
        if not _is_plain(payload.varietyId):
            raise bad("This variety id is not valid.", "varietyId")
        code = card["contributorCode"]
        if code and not (code.replace("-", "").isalnum() and any(ch.isdigit() for ch in code)):
            # A code such as FARMER-12, so that a person's name is not typed here by habit.
            raise err_resp(422, "CARD_CODE_NOT_NAME", "Use a farmer code with a number, such as FARMER-12, not a name.", details="contributorCode")
        if any(k not in CONDITIONS or v not in EVIDENCE for k, v in payload.conditions.items()):
            raise bad("Unknown field problem or evidence.", "conditions")
        card["conditions"] = {c: payload.conditions[c] for c in CONDITIONS if c in payload.conditions}
        low, high = payload.durationMinDays, payload.durationMaxDays
        if (low is None) != (high is None) or (low is not None and not 1 <= low <= high <= 400):
            raise bad("Give both the shortest and the longest number of days, from 1 to 400.", "durationMinDays")
        card["durationMinDays"], card["durationMaxDays"] = low, high
        if card["conditions"] and not card["sourceText"]:
            raise err_resp(422, "CARD_SOURCE_NEEDED", "Say where this knowledge comes from.", details="sourceText")
        if len(_missing(card)) == len(CARD_DETAILS):
            raise bad("Fill in at least one detail.", "card")
        db = connect()
        try:
            with transaction(db, True):
                if not db.execute("SELECT 1 FROM seed_varieties WHERE variety_id=? AND seed_bank_id=?;", (payload.varietyId, state["bank_id"])).fetchone():
                    raise err_resp(404, "VARIETY_NOT_FOUND", "This variety is not in the seed bank.")
                db.execute(CARD_TABLE)
                for guard in CARD_GUARDS:
                    db.execute(guard)
                version = 1 + db.execute(
                    "SELECT COALESCE(MAX(card_version), 0) FROM variety_cards WHERE seed_bank_id=? AND variety_id=?;", (state["bank_id"], payload.varietyId)
                ).fetchone()[0]
                card_id = f"card-{secrets.token_hex(8)}"
                db.execute("INSERT INTO variety_cards VALUES (?,?,?,?,?,?,?,?);", (
                    card_id, state["bank_id"], payload.varietyId, version, json.dumps(card, ensure_ascii=False, sort_keys=True),
                    int(payload.consentToShare), sess["actor_id"], datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                ))
                # Stock does not change, so the ledger revision (and any open sharing proposal) stays valid.
                rev = db.execute("SELECT global_revision FROM seed_banks WHERE seed_bank_id=?;", (state["bank_id"],)).fetchone()[0]
                append_audit(db, state["bank_id"], Actor(sess["actor_id"], sess["role"]), "VARIETY_CARD_SAVED", payload.varietyId, rev, rev,
                             {"cardId": card_id, "version": version, "consentToShare": payload.consentToShare}, entity_type="variety")
            return {"cardId": card_id, "varietyId": payload.varietyId, "version": version, "missing": _missing(card), "detailCount": len(CARD_DETAILS)}
        finally:
            db.close()

    @app.get("/v1/exports/variety-cards.csv")
    def export_variety_cards(vg_session: Optional[str] = Cookie(default=None)) -> PlainTextResponse:
        """Only cards whose contributor agreed to sharing leave the seed bank."""
        def build(db: sqlite3.Connection) -> str:
            names = {r["variety_id"]: r for r in db.execute("SELECT variety_id, name_en, name_ta FROM seed_varieties WHERE seed_bank_id=?;", (state["bank_id"],))}
            buf = io.StringIO()
            out = csv.writer(buf)
            out.writerow(["variety_id", "name_en", "name_ta", "contributor_code", "origin_place", "conditions", "duration_min_days",
                          "duration_max_days", "growing_note", "use_note", "source", "card_version", "saved_at_utc"])
            for vid, c in latest_cards(db, state["bank_id"]).items():
                if c["consentToShare"]:
                    out.writerow([sanitize_csv_cell(x) for x in (
                        vid, names[vid]["name_en"], names[vid]["name_ta"], c["contributorCode"], c["originPlace"],
                        "; ".join(f"{k}: {v}" for k, v in c["conditions"].items()), c["durationMinDays"], c["durationMaxDays"],
                        c["growingNote"], c["useNote"], c["sourceText"], c["version"], c["savedAtUtc"],
                    )])
            return buf.getvalue()
        return PlainTextResponse(content=read(vg_session, build), media_type="text/csv; charset=utf-8")
