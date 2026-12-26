"""VithaiGuard v0.6.0 Domain Transaction Integrity & Ledger Consistency Engine.

Resolves Operational Acceptance Gaps OA-G01 through OA-G11 at the service
transaction boundary while keeping Neon 0.2.1-provisional DDL byte-identical
as the unmigrated baseline authority.
"""
from __future__ import annotations

import hashlib
import json
import secrets
import sqlite3
from collections import defaultdict
from datetime import date, datetime, timezone
from fractions import Fraction
from typing import Any, Dict, List, Optional, Tuple


DISALLOWED_DIRECT_ADJUSTMENT_KINDS = {
    "LOAN_ISSUE",
    "LOAN_RETURN_RECEIPT",
    "REGENERATION_WITHDRAWAL",
    "REGENERATION_HARVEST",
    "DESTRUCTIVE_TEST_SAMPLE",
}

ALLOWED_DIRECT_ADJUSTMENT_KINDS = {
    "PHYSICAL_LOSS",
    "POSITIVE_CORRECTION",
    "REVERSAL_CORRECTION",
}

SUPPORTED_SCHEMA_VERSIONS = {
    "0.2.1-provisional",
    "0.2.2-candidate-oa-g01",
}


class DomainIntegrityError(ValueError):
    def __init__(self, code: str, message: str, status_code: int = 422, details: Any = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def sha256_canonical(obj: Any) -> str:
    return hashlib.sha256(canonical_json(obj).encode("utf-8")).hexdigest()


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def require_exact_int(val: Any, name: str, lo: int = 0, hi: int = 10**9) -> int:
    if isinstance(val, bool) or not isinstance(val, int):
        raise DomainIntegrityError("INVALID_INTEGER", f"{name} must be an exact integer")
    if val < lo or val > hi:
        raise DomainIntegrityError("OUT_OF_RANGE", f"{name} must be between {lo} and {hi}")
    return val


def validate_iso_date(val: str, name: str) -> str:
    if not isinstance(val, str) or len(val) != 10:
        raise DomainIntegrityError("INVALID_DATE", f"{name} must be YYYY-MM-DD")
    try:
        date.fromisoformat(val)
    except ValueError as exc:
        raise DomainIntegrityError("INVALID_DATE", f"{name} is not a valid calendar date: {val}") from exc
    return val


def get_schema_version_and_mode(db: sqlite3.Connection) -> Tuple[str, str]:
    row = db.execute("SELECT schema_version, db_mode FROM db_metadata WHERE singleton_id=1;").fetchone()
    if not row:
        raise DomainIntegrityError("MISSING_DB_METADATA", "db_metadata singleton row missing", 500)
    return str(row[0]), str(row[1])


def append_verified_audit(
    db: sqlite3.Connection,
    *,
    audit_id: str,
    seed_bank_id: str,
    actor_id: str,
    actor_role: str,
    action_type: str,
    entity_type: str,
    entity_id: str,
    payload: Dict[str, Any],
    timestamp_utc: Optional[str] = None,
) -> str:
    """OA-G11: Appends an audit event with validated canonical payload and verified prev_event_hash."""
    ts = timestamp_utc or utc_now_iso()
    prev_row = db.execute(
        "SELECT event_hash FROM audit_events WHERE seed_bank_id=? ORDER BY rowid DESC LIMIT 1;",
        (seed_bank_id,),
    ).fetchone()
    prev_hash = prev_row[0] if prev_row else ("0" * 64)
    rev_row = db.execute("SELECT global_revision FROM seed_banks WHERE seed_bank_id=?;", (seed_bank_id,)).fetchone()
    after_rev = int(rev_row[0]) if rev_row else 0
    before_rev = max(0, after_rev - 1)
    payload_str = canonical_json(payload)
    record = {
        "audit_id": audit_id,
        "seed_bank_id": seed_bank_id,
        "event_timestamp_utc": ts,
        "actor_id": actor_id,
        "actor_role": actor_role,
        "action_type": action_type,
        "entity_type": entity_type,
        "entity_id": entity_id,
        "before_revision": before_rev,
        "after_revision": after_rev,
        "details_json": payload_str,
        "prev_event_hash": prev_hash,
    }
    ev_hash = sha256_canonical(record)
    db.execute(
        """INSERT INTO audit_events
           (audit_id, seed_bank_id, event_timestamp_utc, actor_id, actor_role,
            action_type, entity_type, entity_id, before_revision, after_revision,
            details_json, prev_event_hash, event_hash)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?);""",
        (
            audit_id,
            seed_bank_id,
            ts,
            actor_id,
            actor_role,
            action_type,
            entity_type,
            entity_id,
            before_rev,
            after_rev,
            payload_str,
            prev_hash,
            ev_hash,
        ),
    )
    return ev_hash


def verify_audit_chain(db: sqlite3.Connection) -> Dict[str, Any]:
    """OA-G11: Independently verifies canonical hash chain across all audit_events."""
    cur = db.execute("SELECT * FROM audit_events ORDER BY rowid;")
    cols = [d[0] for d in cur.description]
    last_hash: Dict[str, str] = defaultdict(lambda: "0" * 64)
    invalid: List[Dict[str, Any]] = []
    count = 0
    for row in cur.fetchall():
        count += 1
        rec = dict(zip(cols, row))
        stored_hash = rec.pop("event_hash")
        bank = rec["seed_bank_id"]
        expected_prev = last_hash[bank]
        computed = sha256_canonical(rec)
        if rec["prev_event_hash"] != expected_prev or computed != stored_hash:
            invalid.append(
                {
                    "auditId": rec["audit_id"],
                    "expectedPrevHash": expected_prev,
                    "actualPrevHash": rec["prev_event_hash"],
                    "computedHash": computed,
                    "storedHash": stored_hash,
                }
            )
        last_hash[bank] = stored_hash
    return {
        "valid": len(invalid) == 0,
        "eventCount": count,
        "invalidEntries": invalid,
        "note": "Verifies canonical SHA-256 hash chain integrity; does not prevent privileged out-of-band DB file replacement.",
    }


def _rows(db: sqlite3.Connection, table: str) -> List[Dict[str, Any]]:
    cur = db.execute(f"SELECT * FROM {table};")
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def verify_ledger_consistency(db: sqlite3.Connection) -> Dict[str, Any]:
    """Full OA-G01 through OA-G11 postcondition verifier on committed ledger state."""
    schema_version, db_mode = get_schema_version_and_mode(db)
    asof = date.fromisoformat(db.execute("SELECT vg_as_of();").fetchone()[0])
    findings: List[Dict[str, str]] = []

    def rec(code: str, key: str, severity: str = "ERROR") -> None:
        findings.append({"code": code, "id": str(key), "severity": severity})

    def chk(cond: bool, code: str, key: str) -> None:
        if not cond:
            rec(code, key)

    for fk in db.execute("PRAGMA foreign_key_check;").fetchall():
        rec("FOREIGN_KEY", str(tuple(fk)))
    for ic in db.execute("PRAGMA integrity_check;").fetchall():
        if ic[0] != "ok":
            rec("INTEGRITY", str(ic[0]))

    lots = {x["lot_id"]: x for x in _rows(db, "seed_lots")}
    movs = {x["movement_id"]: x for x in _rows(db, "stock_movements")}
    reqs = {x["request_id"]: x for x in _rows(db, "seed_requests")}
    loans = {x["loan_id"]: x for x in _rows(db, "loan_issues")}
    returns = {x["receipt_id"]: x for x in _rows(db, "return_receipts")}
    regens = {x["reservation_id"]: x for x in _rows(db, "regeneration_reservations")}
    tests = {x["test_id"]: x for x in _rows(db, "quality_tests")}

    balances: Dict[str, int] = defaultdict(int)
    issued_by_req: Dict[str, int] = defaultdict(int)
    credited_by_loan: Dict[str, int] = defaultdict(int)
    harvests_by_res: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    test_debits: Dict[str, List[Dict[str, Any]]] = defaultdict(list)

    for mid, m in movs.items():
        g = m["delta_grams"]
        chk(isinstance(g, int) and not isinstance(g, bool) and g != 0, "MOVEMENT_INTEGER", mid)
        balances[m["lot_id"]] += g
        try:
            chk(date.fromisoformat(m["event_date_local"]) <= asof, "FUTURE_MOVEMENT", mid)
        except ValueError:
            rec("INVALID_MOVEMENT_DATE", mid)
        ek = m["event_kind"]
        se = m["source_event_id"]
        if ek == "LOAN_ISSUE":
            chk(se in loans and loans[se]["issue_movement_id"] == mid, "OA_G02_ORPHAN_LOAN_MOVEMENT", mid)
        elif ek == "LOAN_RETURN_RECEIPT":
            chk(se in returns and returns[se]["receipt_movement_id"] == mid, "OA_G03_ORPHAN_RETURN_MOVEMENT", mid)
        elif ek == "REGENERATION_WITHDRAWAL":
            chk(se in regens and regens[se]["withdrawal_movement_id"] == mid, "OA_G04_ORPHAN_SOWING_MOVEMENT", mid)
        elif ek == "REGENERATION_HARVEST":
            harvests_by_res[se].append(m)
            chk(
                se in regens and regens[se]["reservation_status"] == "HARVESTED" and regens[se]["harvest_lot_id"] == m["lot_id"],
                "OA_G05_ORPHAN_HARVEST_MOVEMENT",
                mid,
            )
        elif ek == "DESTRUCTIVE_TEST_SAMPLE":
            test_debits[se].append(m)
            chk(se in tests and tests[se]["lot_id"] == m["lot_id"], "OA_G06_ORPHAN_TEST_SAMPLE", mid)

    for rid, r in returns.items():
        credited_by_loan[r["loan_id"]] += r["applied_to_contract_grams"]
        m = movs.get(r["receipt_movement_id"])
        chk(
            m is not None and m["event_kind"] == "LOAN_RETURN_RECEIPT" and m["source_event_id"] == rid and m["delta_grams"] == r["received_grams"],
            "OA_G03_RETURN_LINK",
            rid,
        )
        chk(r["applied_to_contract_grams"] + r["excess_grams"] == r["received_grams"], "OA_G03_RETURN_SPLIT", rid)

    for lid, l in loans.items():
        issued_by_req[l["request_id"]] += l["issued_grams"]
        m = movs.get(l["issue_movement_id"])
        chk(
            m is not None and m["event_kind"] == "LOAN_ISSUE" and m["source_event_id"] == lid and m["delta_grams"] == -l["issued_grams"],
            "OA_G02_LOAN_LINK",
            lid,
        )
        outstanding = l["contractual_due_grams"] - credited_by_loan[lid] - l["waived_grams"]
        chk(outstanding >= 0, "OA_G08_LOAN_OVER_SETTLED", lid)
        if l["loan_status"] in ("SETTLED", "WAIVED"):
            chk(outstanding == 0, "OA_G08_SETTLED_WITH_OUTSTANDING_BALANCE", lid)

    for qid, q in reqs.items():
        iss = issued_by_req[qid]
        chk(iss <= q["requested_grams"], "OA_G07_REQUEST_OVER_ISSUED", qid)
        if q["request_status"] == "FULFILLED_FULL":
            chk(iss == q["requested_grams"], "OA_G07_FALSE_FULFILLED_FULL", qid)
        elif q["request_status"] == "FULFILLED_PARTIAL":
            chk(0 < iss < q["requested_grams"], "OA_G07_FALSE_FULFILLED_PARTIAL", qid)
        elif q["request_status"] == "DENIED_SHORTAGE":
            chk(iss == 0, "OA_G07_FALSE_DENIED", qid)

    for rid, rg in regens.items():
        st = rg["reservation_status"]
        wm = rg["withdrawal_movement_id"]
        hl = rg["harvest_lot_id"]
        if st in ("WITHDRAWN_FOR_SOWING", "HARVESTED") or (st == "FAILED" and wm is not None):
            m = movs.get(wm)
            chk(
                m is not None and m["event_kind"] == "REGENERATION_WITHDRAWAL" and m["source_event_id"] == rid and m["delta_grams"] == -rg["reserved_grams"],
                "OA_G04_SOWING_LINK",
                rid,
            )
        if st == "HARVESTED":
            hs = harvests_by_res[rid]
            chk(hl in lots and len(hs) == 1 and hs[0]["lot_id"] == hl and hs[0]["delta_grams"] > 0, "OA_G09_G10_HARVEST_LINK_OR_DUPLICATE", rid)
            if len(hs) == 1 and wm in movs:
                chk(hs[0]["event_date_local"] >= movs[wm]["event_date_local"], "OA_G05_HARVEST_BEFORE_SOWING", rid)
        elif hl is not None:
            rec("OA_G05_HARVEST_LOT_WITHOUT_HARVESTED_STATUS", rid)

    for tid, t in tests.items():
        ds = test_debits[tid]
        chk(sum(-m["delta_grams"] for m in ds) == t["destructive_sample_grams"], "OA_G06_DESTRUCTIVE_SAMPLE_MISMATCH", tid)
        if t["destructive_sample_grams"] > 0:
            chk(len(ds) == 1, "OA_G06_DESTRUCTIVE_SAMPLE_COUNT", tid)

    for lid, b in balances.items():
        chk(b >= 0, "NEGATIVE_LOT_BALANCE", lid)

    audit_res = verify_audit_chain(db)
    for bad in audit_res["invalidEntries"]:
        rec("OA_G11_AUDIT_HASH_CHAIN", bad["auditId"])

    error_count = sum(1 for f in findings if f["severity"] == "ERROR")
    has_exp_c05 = db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='exp_c05_return_intakes';"
    ).fetchone() is not None
    exp_c05_verified: Dict[Tuple[str, str], Dict[str, Any]] = {}
    if has_exp_c05:
        for row in db.execute(
            """SELECT intake_id, incoming_lot_id, receipt_movement_id, received_grams,
                      accepted_grams, rejected_grams, pending_grams,
                      credited_to_contract_grams, excess_accepted_grams, intake_status
               FROM exp_c05_return_intakes;"""
        ).fetchall():
            intake_id, inc_lot, stage1_mov, rcv_g, acc_g, rej_g, pend_g, cred_g, exc_g, st = row
            if st not in ("ACCEPTED_FULL", "ACCEPTED_PARTIAL") or int(acc_g) <= 0 or int(pend_g) != 0:
                continue
            if int(acc_g) + int(rej_g) != int(rcv_g) or int(cred_g) + int(exc_g) != int(acc_g):
                continue
            canon_ret_id = f"ret-{intake_id}"
            ret_rec = returns.get(canon_ret_id)
            if not ret_rec:
                continue
            if (
                ret_rec["incoming_lot_id"] != inc_lot
                or int(ret_rec["received_grams"]) != int(acc_g)
                or int(ret_rec["applied_to_contract_grams"]) != int(cred_g)
                or int(ret_rec["excess_grams"]) != int(exc_g)
            ):
                continue
            lrr_mov = movs.get(ret_rec["receipt_movement_id"])
            if (
                not lrr_mov
                or lrr_mov["event_kind"] != "LOAN_RETURN_RECEIPT"
                or lrr_mov["source_event_id"] != canon_ret_id
                or lrr_mov["lot_id"] != inc_lot
                or int(lrr_mov["delta_grams"]) != int(acc_g)
            ):
                continue
            exp_c05_verified[(f"rev-{intake_id}", stage1_mov)] = {
                "lotId": inc_lot,
                "receivedGrams": int(rcv_g),
                "acceptedGrams": int(acc_g),
                "returnReceiptId": canon_ret_id,
                "returnReceiptMovementId": lrr_mov["movement_id"],
            }

    hist_rows = db.execute(
        """SELECT rev.movement_id, tgt.movement_id, tgt.event_kind, rev.delta_grams, rev.source_event_id, rev.lot_id, tgt.delta_grams
           FROM stock_movements rev
           JOIN stock_movements tgt ON rev.counter_entry_movement_id = tgt.movement_id
           WHERE rev.event_kind = 'REVERSAL_CORRECTION' AND tgt.event_kind <> 'PHYSICAL_LOSS'
           ORDER BY rev.movement_id;"""
    ).fetchall()
    verified_linked_reclassifications = []
    unexplained_historical_reversals = []
    historical_warnings = []
    for r in hist_rows:
        rev_id, tgt_id, tgt_kind, delta_g, src_ev, rev_lot, tgt_delta_g = (
            r[0], r[1], r[2], int(r[3]), str(r[4] or ""), r[5], int(r[6])
        )
        c05_meta = exp_c05_verified.get((src_ev, tgt_id))
        is_verified_exp_c05 = (
            tgt_kind == "EXTERNAL_RECEIPT"
            and c05_meta is not None
            and rev_lot == c05_meta["lotId"]
            and delta_g == -c05_meta["receivedGrams"]
            and tgt_delta_g == c05_meta["receivedGrams"]
        )
        base_entry = {
            "reversalMovementId": rev_id,
            "targetMovementId": tgt_id,
            "targetEventKind": tgt_kind,
            "deltaGrams": delta_g,
            "sourceEventId": src_ev,
        }
        historical_warnings.append(
            {
                **base_entry,
                "provenanceClass": (
                    "VERIFIED_EXPERIMENTAL_LINKED_RECLASSIFICATION"
                    if is_verified_exp_c05
                    else "UNEXPLAINED_STOCK_ONLY_REVERSAL"
                ),
            }
        )
        if is_verified_exp_c05:
            verified_linked_reclassifications.append(
                {
                    **base_entry,
                    "provenanceClass": "VERIFIED_EXPERIMENTAL_LINKED_RECLASSIFICATION",
                    "authoritativeOrdinarySettlement": False,
                }
            )
        else:
            unexplained_historical_reversals.append(
                {
                    **base_entry,
                    "provenanceClass": "UNEXPLAINED_STOCK_ONLY_REVERSAL",
                }
            )

    return {
        "schemaVersion": schema_version,
        "dbMode": db_mode,
        "asOfDateLocal": asof.isoformat(),
        "consistent": error_count == 0,
        "consistencyScope": "STOCK_LEDGER_AND_AUDIT_CHAIN_ONLY_NOT_COMPLETE_CROSS_LEDGER",
        "errorCount": error_count,
        "findings": findings,
        "historicalLinkedReversalWarnings": historical_warnings,
        "verifiedLinkedReclassifications": verified_linked_reclassifications,
        "unexplainedHistoricalReversals": unexplained_historical_reversals,
        "auditChain": audit_res,
    }


# A passed germination test never releases a lot that was put aside for one of these reasons.
_TEST_CANNOT_RELEASE = ("DAMAGED", "EXPIRED", "CONSERVATION_ONLY")


def insert_quality_test(
    db: sqlite3.Connection,
    *,
    test_id: str,
    seed_bank_id: str,
    lot_id: str,
    test_date_local: str,
    test_method: str,
    tested_seed_count: int,
    germinated_seed_count: int,
    pest_damage_observed: int = 0,
    recorded_by: str,
    moisture_pct: Optional[float] = None,
    physical_purity_pct: Optional[float] = None,
    destructive_sample_grams: int = 0,
    notes: Optional[str] = None,
) -> Dict[str, Any]:
    """Stores one germination test and brings the lot's status in line with its newest test.

    Used by the form and by file import, so both judge a test the same way. Call inside a transaction.
    """
    crit = db.execute(
        "SELECT c.min_germination_ratio FROM conservation_criteria c JOIN seed_lots l ON l.variety_id=c.variety_id WHERE l.lot_id=? AND c.is_active=1;",
        (lot_id,),
    ).fetchone()
    min_ratio = Fraction(str(crit[0])) if crit else Fraction(3, 4)
    passed = Fraction(germinated_seed_count, tested_seed_count) >= min_ratio and not pest_damage_observed
    verdict = "PASSED" if passed else "FAILED"
    db.execute(
        """INSERT INTO quality_tests
           (test_id, seed_bank_id, lot_id, test_date_local, test_method,
            tested_seed_count, germinated_seed_count, moisture_pct, physical_purity_pct,
            pest_damage_observed, destructive_sample_grams, reviewer_actor, verdict, notes, created_at_utc)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?);""",
        (
            test_id, seed_bank_id, lot_id, test_date_local, test_method,
            tested_seed_count, germinated_seed_count, moisture_pct, physical_purity_pct,
            int(bool(pest_damage_observed)), destructive_sample_grams, recorded_by, verdict, notes,
            # Microseconds: two tests saved in the same second must keep their order.
            datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
        ),
    )
    # Same "newest test" order as the ledger view, so an older result entered late cannot override a newer one.
    newest = db.execute(
        "SELECT verdict FROM quality_tests WHERE lot_id=? ORDER BY test_date_local DESC, created_at_utc DESC, test_id DESC LIMIT 1;",
        (lot_id,),
    ).fetchone()[0]
    current = db.execute("SELECT distribution_eligibility FROM seed_lots WHERE lot_id=?;", (lot_id,)).fetchone()[0]
    eligibility = current if current in _TEST_CANNOT_RELEASE else ("ELIGIBLE" if newest == "PASSED" else "QUARANTINED")
    db.execute(
        "UPDATE seed_lots SET quality_test_status=?, distribution_eligibility=? WHERE lot_id=?;",
        (newest, eligibility, lot_id),
    )
    return {
        "verdict": verdict,
        "minGerminationRatio": float(min_ratio),
        "lotQualityStatus": newest,
        "distributionEligibility": eligibility,
    }


def post_quality_test_atomic(
    db: sqlite3.Connection,
    *,
    test_id: str,
    seed_bank_id: str,
    lot_id: str,
    season_id: str,
    test_date_local: str,
    test_method: str,
    tested_seed_count: int,
    germinated_seed_count: int,
    moisture_pct: Optional[float],
    physical_purity_pct: Optional[float],
    pest_damage_observed: int,
    destructive_sample_grams: int,
    recorded_by: str,
    notes: Optional[str],
    actor_role: str,
    as_of_date: str,
) -> Dict[str, Any]:
    """OA-G06 + IA-L04: Atomically records quality test and, if destructive_sample_grams > 0,
    posts exactly one linked DESTRUCTIVE_TEST_SAMPLE debit and updates lot eligibility.
    """
    validate_iso_date(test_date_local, "testDateLocal")
    if test_date_local > as_of_date:
        raise DomainIntegrityError("FUTURE_TEST_DATE", "testDateLocal cannot be after trusted server date")
    require_exact_int(tested_seed_count, "sampleSize", 1, 100000)
    require_exact_int(germinated_seed_count, "germinatedCount", 0, tested_seed_count)
    require_exact_int(destructive_sample_grams, "destructiveSampleGrams", 0, 1000000)

    lot = db.execute(
        "SELECT lot_id, variety_id, intake_date_local, measurement_provenance FROM seed_lots WHERE lot_id=? AND seed_bank_id=?;",
        (lot_id, seed_bank_id),
    ).fetchone()
    if not lot:
        raise DomainIntegrityError("LOT_NOT_FOUND", f"Lot {lot_id} not found", 404)
    if test_date_local < lot[2]:
        raise DomainIntegrityError("TEST_BEFORE_INTAKE", "testDateLocal cannot precede lot intake_date_local")

    bal_row = db.execute("SELECT coalesce(sum(delta_grams), 0) FROM stock_movements WHERE lot_id=?;", (lot_id,)).fetchone()
    cur_bal = int(bal_row[0])
    if destructive_sample_grams > cur_bal:
        raise DomainIntegrityError(
            "INSUFFICIENT_LOT_BALANCE_FOR_SAMPLE",
            f"Destructive sample {destructive_sample_grams} g exceeds lot balance {cur_bal} g",
        )

    now = utc_now_iso()

    db.execute("BEGIN IMMEDIATE;")
    try:
        saved = insert_quality_test(
            db,
            test_id=test_id,
            seed_bank_id=seed_bank_id,
            lot_id=lot_id,
            test_date_local=test_date_local,
            test_method=test_method,
            tested_seed_count=tested_seed_count,
            germinated_seed_count=germinated_seed_count,
            moisture_pct=moisture_pct,
            physical_purity_pct=physical_purity_pct,
            pest_damage_observed=pest_damage_observed,
            destructive_sample_grams=destructive_sample_grams,
            recorded_by=recorded_by,
            notes=notes,
        )
        verdict = saved["verdict"]
        movement_id = None
        if destructive_sample_grams > 0:
            movement_id = f"mov-dt-{test_id}"
            db.execute(
                """INSERT INTO stock_movements
                   (movement_id, seed_bank_id, lot_id, season_id, event_kind, delta_grams,
                    source_event_id, line_no, counter_entry_movement_id,
                    actor_id, event_date_local, reason_text, provenance, recorded_at_utc)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?);""",
                (
                    movement_id,
                    seed_bank_id,
                    lot_id,
                    season_id,
                    "DESTRUCTIVE_TEST_SAMPLE",
                    -destructive_sample_grams,
                    test_id,
                    1,
                    None,
                    recorded_by,
                    test_date_local,
                    f"Destructive sample for quality test {test_id}",
                    lot[3],
                    now,
                ),
            )
        db.execute("UPDATE seed_banks SET global_revision = global_revision + 1 WHERE seed_bank_id=?;", (seed_bank_id,))
        append_verified_audit(
            db,
            audit_id=f"aud-qt-{test_id}",
            seed_bank_id=seed_bank_id,
            actor_id=recorded_by,
            actor_role=actor_role,
            action_type="QUALITY_TEST_RECORDED",
            entity_type="quality_tests",
            entity_id=test_id,
            payload={
                "lotId": lot_id,
                "verdict": verdict,
                "testedSeedCount": tested_seed_count,
                "germinatedSeedCount": germinated_seed_count,
                "destructiveSampleGrams": destructive_sample_grams,
                "sampleMovementId": movement_id,
            },
            timestamp_utc=now,
        )
        db.commit()
    except BaseException:
        db.rollback()
        raise

    return {
        "testId": test_id,
        "lotId": lot_id,
        "verdict": verdict,
        "germinationRatio": round(germinated_seed_count / tested_seed_count, 4),
        "minGerminationRatio": saved["minGerminationRatio"],
        "lotQualityStatus": saved["lotQualityStatus"],
        "distributionEligibility": saved["distributionEligibility"],
        "destructiveSampleGrams": destructive_sample_grams,
        "sampleMovementId": movement_id,
    }


def create_regeneration_reservation_atomic(
    db: sqlite3.Connection,
    *,
    reservation_id: str,
    seed_bank_id: str,
    variety_id: str,
    source_lot_id: str,
    target_season_id: str,
    reserved_grams: int,
    plot_slots_required: int,
    recorded_by: str,
    actor_role: str,
    notes: str,
) -> Dict[str, Any]:
    require_exact_int(reserved_grams, "reservedGrams", 1, 10**8)
    require_exact_int(plot_slots_required, "plotSlotsRequired", 1, 1000)

    bal = db.execute(
        "SELECT eligible_unreserved_grams FROM v_lot_physical_balances WHERE lot_id=? AND seed_bank_id=?;",
        (source_lot_id, seed_bank_id),
    ).fetchone()
    if not bal:
        raise DomainIntegrityError("LOT_NOT_FOUND", f"Source lot {source_lot_id} not found", 404)
    if int(bal[0]) < reserved_grams:
        raise DomainIntegrityError(
            "INSUFFICIENT_ELIGIBLE_STOCK",
            f"Requested reservation {reserved_grams} g exceeds eligible unreserved balance {bal[0]} g",
        )
    now = utc_now_iso()
    db.execute("BEGIN IMMEDIATE;")
    try:
        db.execute(
            """INSERT INTO regeneration_reservations
               (reservation_id, seed_bank_id, variety_id, source_lot_id, target_season_id,
                reserved_grams, plot_cost_units, reservation_status, withdrawal_movement_id,
                harvest_lot_id, reviewed_by_actor, rationale, created_at_utc)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?);""",
            (
                reservation_id,
                seed_bank_id,
                variety_id,
                source_lot_id,
                target_season_id,
                reserved_grams,
                plot_slots_required,
                "COMMITTED",
                None,
                None,
                recorded_by,
                notes,
                now,
            ),
        )
        db.execute("UPDATE seed_banks SET global_revision = global_revision + 1 WHERE seed_bank_id=?;", (seed_bank_id,))
        append_verified_audit(
            db,
            audit_id=f"aud-reg-c-{reservation_id}",
            seed_bank_id=seed_bank_id,
            actor_id=recorded_by,
            actor_role=actor_role,
            action_type="REGENERATION_COMMITTED",
            entity_type="regeneration_reservations",
            entity_id=reservation_id,
            payload={"sourceLotId": source_lot_id, "reservedGrams": reserved_grams, "plotSlots": plot_slots_required},
            timestamp_utc=now,
        )
        db.commit()
    except BaseException:
        db.rollback()
        raise
    return {"reservationId": reservation_id, "status": "COMMITTED", "reservedGrams": reserved_grams}


def sow_regeneration_atomic(
    db: sqlite3.Connection,
    *,
    reservation_id: str,
    seed_bank_id: str,
    sow_date_local: str,
    recorded_by: str,
    actor_role: str,
    as_of_date: str,
    idempotency_key: str,
) -> Dict[str, Any]:
    """OA-G04: Atomically posts REGENERATION_WITHDRAWAL movement and transitions reservation
    to WITHDRAWN_FOR_SOWING in one transaction.
    """
    validate_iso_date(sow_date_local, "sowDateLocal")
    if sow_date_local > as_of_date:
        raise DomainIntegrityError("FUTURE_SOW_DATE", "sowDateLocal cannot be after trusted server date")

    res = db.execute(
        """SELECT reservation_id, variety_id, source_lot_id, target_season_id, reserved_grams,
                  reservation_status, withdrawal_movement_id
           FROM regeneration_reservations WHERE reservation_id=? AND seed_bank_id=?;""",
        (reservation_id, seed_bank_id),
    ).fetchone()
    if not res:
        raise DomainIntegrityError("RESERVATION_NOT_FOUND", f"Reservation {reservation_id} not found", 404)
    if res[5] != "COMMITTED":
        raise DomainIntegrityError(
            "INVALID_RESERVATION_STATE",
            f"Reservation {reservation_id} is {res[5]}; only COMMITTED reservations can be sown",
            409,
        )
    lot_prov = db.execute("SELECT measurement_provenance FROM seed_lots WHERE lot_id=?;", (res[2],)).fetchone()[0]
    phys_bal = int(db.execute("SELECT coalesce(sum(delta_grams), 0) FROM stock_movements WHERE lot_id=?;", (res[2],)).fetchone()[0])
    if phys_bal < int(res[4]):
        raise DomainIntegrityError(
            "INSUFFICIENT_PHYSICAL_STOCK",
            f"Sowing withdrawal {res[4]} g exceeds physical balance {phys_bal} g",
        )

    mov_id = f"mov-sow-{reservation_id}"
    now = utc_now_iso()
    db.execute("BEGIN IMMEDIATE;")
    try:
        db.execute(
            """INSERT INTO stock_movements
               (movement_id, seed_bank_id, lot_id, season_id, event_kind, delta_grams,
                source_event_id, line_no, counter_entry_movement_id,
                actor_id, event_date_local, reason_text, provenance, recorded_at_utc)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?);""",
            (
                mov_id,
                seed_bank_id,
                res[2],
                res[3],
                "REGENERATION_WITHDRAWAL",
                -int(res[4]),
                reservation_id,
                1,
                None,
                recorded_by,
                sow_date_local,
                f"Sowing withdrawal for reservation {reservation_id} (key={idempotency_key})",
                lot_prov,
                now,
            ),
        )
        db.execute(
            """UPDATE regeneration_reservations
               SET reservation_status='WITHDRAWN_FOR_SOWING', withdrawal_movement_id=?
               WHERE reservation_id=?;""",
            (mov_id, reservation_id),
        )
        db.execute("UPDATE seed_banks SET global_revision = global_revision + 1 WHERE seed_bank_id=?;", (seed_bank_id,))
        append_verified_audit(
            db,
            audit_id=f"aud-sow-{reservation_id}",
            seed_bank_id=seed_bank_id,
            actor_id=recorded_by,
            actor_role=actor_role,
            action_type="REGENERATION_SOWN",
            entity_type="regeneration_reservations",
            entity_id=reservation_id,
            payload={"withdrawalMovementId": mov_id, "withdrawnGrams": int(res[4]), "sowDateLocal": sow_date_local},
            timestamp_utc=now,
        )
        db.commit()
    except BaseException:
        db.rollback()
        raise
    return {
        "reservationId": reservation_id,
        "status": "WITHDRAWN_FOR_SOWING",
        "withdrawalMovementId": mov_id,
        "withdrawnGrams": int(res[4]),
    }


def harvest_regeneration_atomic(
    db: sqlite3.Connection,
    *,
    reservation_id: str,
    seed_bank_id: str,
    harvest_event_id: str,
    harvest_lot_code: str,
    harvested_grams: int,
    harvest_date_local: str,
    recorded_by: str,
    actor_role: str,
    as_of_date: str,
) -> Dict[str, Any]:
    """OA-G05 + OA-G09 + OA-G10: Atomically records exactly one measured positive harvest lot
    and REGENERATION_HARVEST movement linked to an authorized WITHDRAWN_FOR_SOWING reservation.
    """
    validate_iso_date(harvest_date_local, "harvestDateLocal")
    if harvest_date_local > as_of_date:
        raise DomainIntegrityError("FUTURE_HARVEST_DATE", "harvestDateLocal cannot be after trusted server date")
    if isinstance(harvested_grams, bool) or not isinstance(harvested_grams, int) or harvested_grams <= 0:
        raise DomainIntegrityError(
            "ZERO_OR_INVALID_HARVEST_OA_G10",
            "harvestedGrams must be a positive integer; zero yield must be recorded via failure workflow, not HARVESTED.",
        )

    res = db.execute(
        """SELECT reservation_id, variety_id, source_lot_id, target_season_id,
                  reservation_status, withdrawal_movement_id, harvest_lot_id
           FROM regeneration_reservations WHERE reservation_id=? AND seed_bank_id=?;""",
        (reservation_id, seed_bank_id),
    ).fetchone()
    if not res:
        raise DomainIntegrityError("RESERVATION_NOT_FOUND", f"Reservation {reservation_id} not found", 404)
    if res[4] == "HARVESTED" or res[6] is not None:
        raise DomainIntegrityError(
            "DUPLICATE_HARVEST_OA_G09",
            f"Reservation {reservation_id} already has an authoritative harvest recorded ({res[6]}).",
            409,
        )
    if res[4] != "WITHDRAWN_FOR_SOWING" or not res[5]:
        raise DomainIntegrityError(
            "UNAUTHORIZED_HARVEST_OA_G05",
            f"Reservation {reservation_id} is {res[4]}; harvest requires WITHDRAWN_FOR_SOWING with linked sowing withdrawal.",
            422,
        )

    sow_date = db.execute("SELECT event_date_local FROM stock_movements WHERE movement_id=?;", (res[5],)).fetchone()[0]
    if harvest_date_local < sow_date:
        raise DomainIntegrityError(
            "HARVEST_BEFORE_SOWING_OA_G05",
            f"harvestDateLocal ({harvest_date_local}) cannot precede sowing date ({sow_date}).",
        )

    existing_h = db.execute(
        "SELECT movement_id FROM stock_movements WHERE event_kind='REGENERATION_HARVEST' AND source_event_id=?;",
        (reservation_id,),
    ).fetchone()
    if existing_h:
        raise DomainIntegrityError("DUPLICATE_HARVEST_OA_G09", f"Duplicate harvest movement blocked for {reservation_id}.", 409)

    _, db_mode = get_schema_version_and_mode(db)
    prov = "SYNTHETIC_FIXTURE" if db_mode == "SYNTHETIC_ISOLATED" else "RECORDED_MEASUREMENT"
    harvest_lot_id = f"lot-harv-{harvest_event_id}"
    mov_id = f"mov-harv-{harvest_event_id}"
    now = utc_now_iso()

    db.execute("BEGIN IMMEDIATE;")
    try:
        db.execute(
            """INSERT INTO seed_lots
               (lot_id, seed_bank_id, variety_id, lot_code, intake_date_local, expiry_date_local,
                source_type, quality_test_status, distribution_eligibility, measurement_provenance,
                is_archived, created_at_utc)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?);""",
            (
                harvest_lot_id,
                seed_bank_id,
                res[1],
                harvest_lot_code,
                harvest_date_local,
                None,
                "REGENERATION_HARVEST",
                "UNTESTED",
                "HOLD_UNTESTED",
                prov,
                0,
                now,
            ),
        )
        db.execute(
            """INSERT INTO stock_movements
               (movement_id, seed_bank_id, lot_id, season_id, event_kind, delta_grams,
                source_event_id, line_no, counter_entry_movement_id,
                actor_id, event_date_local, reason_text, provenance, recorded_at_utc)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?);""",
            (
                mov_id,
                seed_bank_id,
                harvest_lot_id,
                res[3],
                "REGENERATION_HARVEST",
                harvested_grams,
                reservation_id,
                1,
                None,
                recorded_by,
                harvest_date_local,
                f"Measured regeneration harvest ({harvest_event_id})",
                prov,
                now,
            ),
        )
        db.execute(
            """UPDATE regeneration_reservations
               SET reservation_status='HARVESTED', harvest_lot_id=?
               WHERE reservation_id=?;""",
            (harvest_lot_id, reservation_id),
        )
        db.execute("UPDATE seed_banks SET global_revision = global_revision + 1 WHERE seed_bank_id=?;", (seed_bank_id,))
        append_verified_audit(
            db,
            audit_id=f"aud-harv-{harvest_event_id}",
            seed_bank_id=seed_bank_id,
            actor_id=recorded_by,
            actor_role=actor_role,
            action_type="REGENERATION_HARVESTED",
            entity_type="regeneration_reservations",
            entity_id=reservation_id,
            payload={
                "harvestEventId": harvest_event_id,
                "harvestLotId": harvest_lot_id,
                "harvestMovementId": mov_id,
                "harvestedGrams": harvested_grams,
                "harvestDateLocal": harvest_date_local,
            },
            timestamp_utc=now,
        )
        db.commit()
    except BaseException:
        db.rollback()
        raise

    return {
        "reservationId": reservation_id,
        "status": "HARVESTED",
        "harvestLotId": harvest_lot_id,
        "harvestMovementId": mov_id,
        "harvestedGrams": harvested_grams,
    }


def fail_regeneration_atomic(
    db: sqlite3.Connection,
    *,
    reservation_id: str,
    seed_bank_id: str,
    reason: str,
    recorded_by: str,
    actor_role: str,
) -> Dict[str, Any]:
    """OA-G01: Records failed regeneration honestly without fictional return or empty harvest lot.
    Post-sowing failure preserves withdrawal_movement_id and requires candidate migration 0.2.2-candidate-oa-g01.
    """
    schema_version, _ = get_schema_version_and_mode(db)
    res = db.execute(
        "SELECT reservation_status, withdrawal_movement_id, harvest_lot_id FROM regeneration_reservations WHERE reservation_id=? AND seed_bank_id=?;",
        (reservation_id, seed_bank_id),
    ).fetchone()
    if not res:
        raise DomainIntegrityError("RESERVATION_NOT_FOUND", f"Reservation {reservation_id} not found", 404)
    if res[0] in ("HARVESTED", "FAILED", "CANCELLED"):
        raise DomainIntegrityError("INVALID_RESERVATION_STATE", f"Cannot mark {res[0]} reservation as FAILED", 409)
    if res[1] is not None and schema_version == "0.2.1-provisional":
        raise DomainIntegrityError(
            "MIGRATION_REQUIRED_OA_G01",
            "Post-sowing FAILED state requires approved OA-G01 schema migration (0.2.2-candidate-oa-g01); unmigrated 0.2.1-provisional blocks post-sow FAILED.",
            422,
        )
    now = utc_now_iso()
    db.execute("BEGIN IMMEDIATE;")
    try:
        db.execute(
            "UPDATE regeneration_reservations SET reservation_status='FAILED', rationale=? WHERE reservation_id=?;",
            (f"FAILED: {reason}", reservation_id),
        )
        db.execute("UPDATE seed_banks SET global_revision = global_revision + 1 WHERE seed_bank_id=?;", (seed_bank_id,))
        append_verified_audit(
            db,
            audit_id=f"aud-fail-{reservation_id}",
            seed_bank_id=seed_bank_id,
            actor_id=recorded_by,
            actor_role=actor_role,
            action_type="REGENERATION_FAILED",
            entity_type="regeneration_reservations",
            entity_id=reservation_id,
            payload={"reason": reason, "withdrawalPreserved": res[1] is not None, "withdrawalMovementId": res[1]},
            timestamp_utc=now,
        )
        db.commit()
    except BaseException:
        db.rollback()
        raise
    return {
        "reservationId": reservation_id,
        "status": "FAILED",
        "withdrawalPreserved": res[1] is not None,
        "withdrawalMovementId": res[1],
    }


def update_request_status_guarded(
    db: sqlite3.Connection,
    *,
    request_id: str,
    seed_bank_id: str,
    new_status: str,
    recorded_by: str,
    actor_role: str,
) -> Dict[str, Any]:
    """OA-G07: Derives/enforces request status strictly from actual cumulative issued grams."""
    req = db.execute(
        "SELECT requested_grams, request_status FROM seed_requests WHERE request_id=? AND seed_bank_id=?;",
        (request_id, seed_bank_id),
    ).fetchone()
    if not req:
        raise DomainIntegrityError("REQUEST_NOT_FOUND", f"Request {request_id} not found", 404)
    requested_g = int(req[0])
    issued_g = int(
        db.execute("SELECT coalesce(sum(issued_grams), 0) FROM loan_issues WHERE request_id=?;", (request_id,)).fetchone()[0]
    )
    if new_status == "FULFILLED_FULL" and issued_g != requested_g:
        raise DomainIntegrityError(
            "FALSE_FULFILLMENT_OA_G07",
            f"Cannot mark FULFILLED_FULL: issued {issued_g} g != requested {requested_g} g.",
        )
    if new_status == "FULFILLED_PARTIAL" and not (0 < issued_g < requested_g):
        raise DomainIntegrityError(
            "FALSE_PARTIAL_OA_G07",
            f"Cannot mark FULFILLED_PARTIAL: issued {issued_g} g not strictly between 0 and {requested_g} g.",
        )
    if new_status == "DENIED_SHORTAGE" and issued_g != 0:
        raise DomainIntegrityError(
            "FALSE_DENIED_OA_G07",
            f"Cannot mark DENIED_SHORTAGE: request already has {issued_g} g issued.",
        )
    if new_status not in ("OPEN", "FULFILLED_FULL", "FULFILLED_PARTIAL", "DENIED_SHORTAGE", "CANCELLED"):
        raise DomainIntegrityError("INVALID_REQUEST_STATUS", f"Unsupported status {new_status}")

    now = utc_now_iso()
    db.execute("BEGIN IMMEDIATE;")
    try:
        db.execute("UPDATE seed_requests SET request_status=? WHERE request_id=?;", (new_status, request_id))
        db.execute("UPDATE seed_banks SET global_revision = global_revision + 1 WHERE seed_bank_id=?;", (seed_bank_id,))
        append_verified_audit(
            db,
            audit_id=f"aud-req-{request_id}-{new_status}-{secrets.token_hex(8)}",
            seed_bank_id=seed_bank_id,
            actor_id=recorded_by,
            actor_role=actor_role,
            action_type="REQUEST_STATUS_UPDATED",
            entity_type="seed_requests",
            entity_id=request_id,
            payload={"oldStatus": req[1], "newStatus": new_status, "issuedGrams": issued_g, "requestedGrams": requested_g},
            timestamp_utc=now,
        )
        db.commit()
    except BaseException:
        db.rollback()
        raise
    return {"requestId": request_id, "requestStatus": new_status, "issuedGrams": issued_g, "requestedGrams": requested_g}


def waive_or_settle_loan_guarded(
    db: sqlite3.Connection,
    *,
    loan_id: str,
    seed_bank_id: str,
    waive_grams: int,
    target_status: str,
    reason: str,
    recorded_by: str,
    actor_role: str,
) -> Dict[str, Any]:
    """OA-G08: Ensures SETTLED/WAIVED requires exact zero remaining contractual balance
    after accepted credits and authorized waivers. Preserves immutable contractual_due_grams (IA-L05).
    """
    require_exact_int(waive_grams, "waiveGrams", 0, 10**8)
    loan = db.execute(
        "SELECT contractual_due_grams, waived_grams, loan_status FROM loan_issues WHERE loan_id=? AND seed_bank_id=?;",
        (loan_id, seed_bank_id),
    ).fetchone()
    if not loan:
        raise DomainIntegrityError("LOAN_NOT_FOUND", f"Loan {loan_id} not found", 404)
    credited = int(
        db.execute("SELECT coalesce(sum(applied_to_contract_grams), 0) FROM return_receipts WHERE loan_id=?;", (loan_id,)).fetchone()[0]
    )
    new_waived = int(loan[1]) + waive_grams
    outstanding = int(loan[0]) - credited - new_waived
    if outstanding < 0:
        raise DomainIntegrityError("LOAN_OVER_WAIVED_OA_G08", "Waiver would make remaining contractual balance negative.")
    if target_status in ("SETTLED", "WAIVED") and outstanding != 0:
        raise DomainIntegrityError(
            "LOAN_BALANCE_NONZERO_OA_G08",
            f"Cannot mark loan {target_status}: remaining contractual balance is {outstanding} g (must be 0 g).",
        )
    if target_status not in ("OPEN", "PARTIALLY_SETTLED", "SETTLED", "WAIVED", "OVERDUE"):
        raise DomainIntegrityError("INVALID_LOAN_STATUS", f"Unsupported loan status {target_status}")

    now = utc_now_iso()
    db.execute("BEGIN IMMEDIATE;")
    try:
        db.execute(
            "UPDATE loan_issues SET waived_grams=?, loan_status=?, waiver_reason=CASE WHEN ?>0 THEN ? ELSE waiver_reason END WHERE loan_id=?;",
            (new_waived, target_status, waive_grams, reason, loan_id),
        )
        db.execute("UPDATE seed_banks SET global_revision = global_revision + 1 WHERE seed_bank_id=?;", (seed_bank_id,))
        append_verified_audit(
            db,
            audit_id=f"aud-loan-{loan_id}-{new_waived}-{secrets.token_hex(8)}",
            seed_bank_id=seed_bank_id,
            actor_id=recorded_by,
            actor_role=actor_role,
            action_type="LOAN_STATUS_UPDATED",
            entity_type="loan_issues",
            entity_id=loan_id,
            payload={
                "oldStatus": loan[2],
                "newStatus": target_status,
                "waiveGrams": waive_grams,
                "totalWaivedGrams": new_waived,
                "outstandingGrams": outstanding,
                "reason": reason,
            },
            timestamp_utc=now,
        )
        db.commit()
    except BaseException:
        db.rollback()
        raise
    return {
        "loanId": loan_id,
        "loanStatus": target_status,
        "contractualDueGrams": int(loan[0]),
        "creditedGrams": credited,
        "waivedGrams": new_waived,
        "outstandingGrams": outstanding,
    }
