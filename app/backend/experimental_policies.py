"""VithaiGuard v0.7.0 Isolated Synthetic Policy Experiments (C05 & B-PART).

AUTHORIZATION RESTRICTION:
- C05 (quality-accepted delayed return settlement) and B-PART (cumulative partial
  allocation) remain UNAPPROVED operational policies.
- These workflows execute ONLY on SYNTHETIC_ISOLATED workspaces when explicitly
  invoked via /v1/experimental/* with the required opt-in header.
- Ordinary operational routes (/v1/returns, /v1/planning/allocation/*) remain
  strictly fail-closed and unchanged.
"""
from __future__ import annotations

import json
import secrets
import sqlite3
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

CAND_ROOT = Path(__file__).resolve().parent.parent
BRIDGE_DIR = CAND_ROOT / "engine" / "bridge_v04"
if str(BRIDGE_DIR) not in sys.path:
    sys.path.insert(0, str(BRIDGE_DIR))

from partial_candidate import repayment_compatible_unit, solve as solve_cumulative_bpart  # noqa: E402
from domain_integrity import (  # noqa: E402
    DomainIntegrityError,
    append_verified_audit,
    canonical_json,
    get_schema_version_and_mode,
    require_exact_int,
    sha256_canonical,
    utc_now_iso,
    validate_iso_date,
)

C05_TABLES_SQL = """
CREATE TABLE IF NOT EXISTS exp_c05_return_intakes (
    intake_id TEXT PRIMARY KEY,
    seed_bank_id TEXT NOT NULL,
    loan_id TEXT NOT NULL REFERENCES loan_issues(loan_id),
    incoming_lot_id TEXT NOT NULL REFERENCES seed_lots(lot_id),
    receipt_movement_id TEXT NOT NULL REFERENCES stock_movements(movement_id),
    received_grams INTEGER NOT NULL CHECK (received_grams > 0),
    pending_grams INTEGER NOT NULL CHECK (pending_grams >= 0),
    accepted_grams INTEGER NOT NULL DEFAULT 0 CHECK (accepted_grams >= 0),
    rejected_grams INTEGER NOT NULL DEFAULT 0 CHECK (rejected_grams >= 0),
    credited_to_contract_grams INTEGER NOT NULL DEFAULT 0 CHECK (credited_to_contract_grams >= 0),
    excess_accepted_grams INTEGER NOT NULL DEFAULT 0 CHECK (excess_accepted_grams >= 0),
    intake_status TEXT NOT NULL CHECK (intake_status IN ('QUARANTINED_PENDING_QUALITY','ACCEPTED_FULL','ACCEPTED_PARTIAL','REJECTED')),
    intake_date_local TEXT NOT NULL,
    recorded_by TEXT NOT NULL,
    created_at_utc TEXT NOT NULL,
    CHECK (pending_grams + accepted_grams + rejected_grams = received_grams),
    CHECK (credited_to_contract_grams + excess_accepted_grams = accepted_grams)
);
"""


def _require_synthetic_isolated(db: sqlite3.Connection) -> None:
    _, mode = get_schema_version_and_mode(db)
    if mode != "SYNTHETIC_ISOLATED":
        raise DomainIntegrityError(
            "EXPERIMENTAL_POLICY_SYNTHETIC_ONLY",
            "Experimental C05 / B-PART workflows are strictly restricted to SYNTHETIC_ISOLATED workspaces.",
            403,
        )


def ensure_c05_experimental_tables(db: sqlite3.Connection) -> None:
    _require_synthetic_isolated(db)
    db.executescript(C05_TABLES_SQL)


def c05_record_physical_intake(
    db: sqlite3.Connection,
    *,
    seed_bank_id: str,
    loan_id: str,
    received_grams: int,
    intake_date_local: str,
    reason: str,
    actor_id: str,
    actor_role: str,
    idempotency_key: str,
    as_of_date: str,
) -> Dict[str, Any]:
    """Stage 1 of IA-07 (C05): Records physical return into a QUARANTINED incoming lot.
    Contractual debt credit is STRICTLY 0 g until quality assessment completes;
    pending grams are NEVER classified as excess.
    """
    ensure_c05_experimental_tables(db)
    require_exact_int(received_grams, "receivedGrams", 1, 10**8)
    validate_iso_date(intake_date_local, "intakeDateLocal")
    if intake_date_local > as_of_date:
        raise DomainIntegrityError("FUTURE_INTAKE_DATE", "intakeDateLocal cannot exceed trusted server date")

    op = "EXP_C05_INTAKE"
    payload_fp = sha256_canonical({"loanId": loan_id, "receivedGrams": received_grams, "date": intake_date_local, "reason": reason})
    existing = db.execute(
        "SELECT payload_sha256, response_body_json FROM idempotency_records WHERE client_id=? AND operation_name=? AND idempotency_key=?;",
        (actor_id, op, idempotency_key),
    ).fetchone()
    if existing:
        if existing[0] != payload_fp:
            raise DomainIntegrityError("IDEMPOTENCY_COLLISION", "Idempotency key reused with different payload", 409)
        return json.loads(existing[1])

    loan = db.execute(
        "SELECT loan_id, lot_id, issue_date_local, contractual_due_grams, waived_grams FROM loan_issues WHERE loan_id=? AND seed_bank_id=?;",
        (loan_id, seed_bank_id),
    ).fetchone()
    if not loan:
        raise DomainIntegrityError("LOAN_NOT_FOUND", f"Loan {loan_id} not found", 404)
    if intake_date_local < loan[2]:
        raise DomainIntegrityError("RECEIPT_PRECEDES_ISSUE", "Physical intake cannot precede loan issue date")

    src_var = db.execute("SELECT variety_id FROM seed_lots WHERE lot_id=?;", (loan[1],)).fetchone()[0]
    intake_id = f"c05-in-{secrets.token_hex(4)}"
    lot_id = f"lot-ret-{secrets.token_hex(4)}"
    mov_id = f"mov-ret-{secrets.token_hex(4)}"
    now = utc_now_iso()

    db.execute("BEGIN IMMEDIATE;")
    try:
        db.execute(
            """INSERT INTO seed_lots
               (lot_id, seed_bank_id, variety_id, lot_code, intake_date_local, expiry_date_local,
                source_type, quality_test_status, distribution_eligibility, measurement_provenance,
                is_archived, created_at_utc)
               VALUES (?,?,?,?,?,NULL,'LOAN_RETURN_RECEIPT','UNTESTED','QUARANTINED','SYNTHETIC_FIXTURE',0,?);""",
            (lot_id, seed_bank_id, src_var, f"RET-{intake_id[-6:].upper()}", intake_date_local, now),
        )
        db.execute(
            """INSERT INTO stock_movements
               (movement_id, seed_bank_id, lot_id, season_id, event_kind, delta_grams,
                source_event_id, line_no, counter_entry_movement_id, actor_id,
                event_date_local, reason_text, provenance, recorded_at_utc)
               VALUES (?,?,?,NULL,'EXTERNAL_RECEIPT',?,?,1,NULL,?,?,?,'SYNTHETIC_FIXTURE',?);""",
            (mov_id, seed_bank_id, lot_id, received_grams, intake_id, actor_id, intake_date_local, reason, now),
        )
        db.execute(
            """INSERT INTO exp_c05_return_intakes
               (intake_id, seed_bank_id, loan_id, incoming_lot_id, receipt_movement_id,
                received_grams, pending_grams, accepted_grams, rejected_grams,
                credited_to_contract_grams, excess_accepted_grams, intake_status,
                intake_date_local, recorded_by, created_at_utc)
               VALUES (?,?,?,?,?,?,?,0,0,0,0,'QUARANTINED_PENDING_QUALITY',?,?,?);""",
            (intake_id, seed_bank_id, loan_id, lot_id, mov_id, received_grams, received_grams, intake_date_local, actor_id, now),
        )
        db.execute("UPDATE seed_banks SET global_revision = global_revision + 1 WHERE seed_bank_id=?;", (seed_bank_id,))
        res = {
            "mode": "SYNTHETIC_C05_EXPERIMENT",
            "intakeId": intake_id,
            "loanId": loan_id,
            "incomingLotId": lot_id,
            "receiptMovementId": mov_id,
            "receivedGrams": received_grams,
            "pendingGrams": received_grams,
            "creditedGrams": 0,
            "excessAcceptedGrams": 0,
            "intakeStatus": "QUARANTINED_PENDING_QUALITY",
        }
        append_verified_audit(
            db,
            audit_id=f"aud-c05-in-{intake_id}",
            seed_bank_id=seed_bank_id,
            actor_id=actor_id,
            actor_role=actor_role,
            action_type="EXP_C05_PHYSICAL_INTAKE",
            entity_type="exp_c05_return_intakes",
            entity_id=intake_id,
            payload=res,
            timestamp_utc=now,
        )
        db.execute(
            "INSERT INTO idempotency_records VALUES (?,?,?,?,?,?,?);",
            (actor_id, op, idempotency_key, payload_fp, 201, canonical_json(res), now),
        )
        db.commit()
        return res
    except BaseException:
        db.rollback()
        raise


def c05_resolve_quality_settlement(
    db: sqlite3.Connection,
    *,
    seed_bank_id: str,
    intake_id: str,
    accepted_grams: int,
    rejected_grams: int,
    quality_test_id: Optional[str],
    reason: str,
    actor_id: str,
    actor_role: str,
    idempotency_key: str,
) -> Dict[str, Any]:
    """Stage 2 of IA-07 (C05): Resolves quarantined return intake into accepted & rejected
    quantities (supporting full acceptance, partial acceptance, or full rejection), applies
    contractual credit strictly up to remaining obligation, and records excess separately.
    Never double-counts physical seed mass.
    """
    ensure_c05_experimental_tables(db)
    require_exact_int(accepted_grams, "acceptedGrams", 0, 10**8)
    require_exact_int(rejected_grams, "rejectedGrams", 0, 10**8)

    op = "EXP_C05_SETTLE"
    payload_fp = sha256_canonical(
        {"intakeId": intake_id, "acceptedGrams": accepted_grams, "rejectedGrams": rejected_grams, "testId": quality_test_id, "reason": reason}
    )
    existing = db.execute(
        "SELECT payload_sha256, response_body_json FROM idempotency_records WHERE client_id=? AND operation_name=? AND idempotency_key=?;",
        (actor_id, op, idempotency_key),
    ).fetchone()
    if existing:
        if existing[0] != payload_fp:
            raise DomainIntegrityError("IDEMPOTENCY_COLLISION", "Idempotency key reused with different payload", 409)
        return json.loads(existing[1])

    row = db.execute(
        "SELECT loan_id, incoming_lot_id, received_grams, intake_status, receipt_movement_id, intake_date_local FROM exp_c05_return_intakes WHERE intake_id=? AND seed_bank_id=?;",
        (intake_id, seed_bank_id),
    ).fetchone()
    if not row:
        raise DomainIntegrityError("INTAKE_NOT_FOUND", f"Intake {intake_id} not found", 404)
    if row[3] != "QUARANTINED_PENDING_QUALITY":
        raise DomainIntegrityError("INTAKE_ALREADY_RESOLVED", f"Intake {intake_id} already resolved ({row[3]})", 409)
    received = int(row[2])
    if accepted_grams + rejected_grams != received:
        raise DomainIntegrityError(
            "MASS_CONSERVATION_MISMATCH",
            f"acceptedGrams ({accepted_grams}) + rejectedGrams ({rejected_grams}) must equal receivedGrams ({received}).",
        )

    loan_id, lot_id, stage1_mov_id, intake_date_local = row[0], row[1], row[4], row[5]
    as_of_date = db.execute("SELECT vg_as_of();").fetchone()[0]

    # P07: Require actual valid, dated, linked quality_tests evidence on incoming_lot_id
    if quality_test_id:
        qt_row = db.execute(
            "SELECT test_id, test_date_local, verdict FROM quality_tests WHERE test_id=? AND lot_id=? AND seed_bank_id=?;",
            (quality_test_id, lot_id, seed_bank_id),
        ).fetchone()
    else:
        qt_row = db.execute(
            "SELECT test_id, test_date_local, verdict FROM quality_tests WHERE lot_id=? AND seed_bank_id=? ORDER BY test_date_local DESC, created_at_utc DESC LIMIT 1;",
            (lot_id, seed_bank_id),
        ).fetchone()
    if not qt_row:
        raise DomainIntegrityError(
            "QUALITY_EVIDENCE_REQUIRED",
            f"C05 quality settlement requires a linked quality_tests record on lot {lot_id}; 0 g credited.",
            422,
        )
    if qt_row[1] < intake_date_local or qt_row[1] > as_of_date:
        raise DomainIntegrityError(
            "INVALID_QUALITY_TEST_DATE",
            f"Linked quality test {qt_row[0]} date {qt_row[1]} must lie between intake date {intake_date_local} and {as_of_date}.",
            422,
        )
    if accepted_grams > 0 and qt_row[2] != "PASSED":
        raise DomainIntegrityError(
            "QUALITY_TEST_NOT_PASSED",
            f"Cannot accept {accepted_grams} g under quality test {qt_row[0]} with verdict {qt_row[2]}.",
            422,
        )
    linked_test_id = qt_row[0]
    loan = db.execute("SELECT contractual_due_grams, waived_grams FROM loan_issues WHERE loan_id=?;", (loan_id,)).fetchone()
    prior_credited = int(
        db.execute("SELECT coalesce(sum(applied_to_contract_grams), 0) FROM return_receipts WHERE loan_id=?;", (loan_id,)).fetchone()[0]
    )
    remaining_before = max(0, int(loan[0]) - int(loan[1]) - prior_credited)
    credited = min(accepted_grams, remaining_before)
    excess = accepted_grams - credited
    remaining_after = remaining_before - credited

    if accepted_grams == received:
        new_status = "ACCEPTED_FULL"
        lot_elig, lot_qt = "ELIGIBLE", "PASSED"
    elif accepted_grams == 0:
        new_status = "REJECTED"
        lot_elig, lot_qt = "HOLD_FAILED_QUALITY", "FAILED"
    else:
        new_status = "ACCEPTED_PARTIAL"
        lot_elig, lot_qt = "ELIGIBLE", "PASSED"

    new_loan_status = "SETTLED" if remaining_after == 0 else ("PARTIALLY_SETTLED" if (prior_credited + credited) > 0 else "OPEN")
    now = utc_now_iso()

    db.execute("BEGIN IMMEDIATE;")
    try:
        db.execute(
            """UPDATE exp_c05_return_intakes
               SET pending_grams=0, accepted_grams=?, rejected_grams=?,
                   credited_to_contract_grams=?, excess_accepted_grams=?, intake_status=?
               WHERE intake_id=?;""",
            (accepted_grams, rejected_grams, credited, excess, new_status, intake_id),
        )
        # P08: Canonical accounting via return_receipts + LOAN_RETURN_RECEIPT without double-counting physical mass
        rej_mov_id = None
        canon_receipt_id = None
        canon_mov_id = None
        if accepted_grams > 0:
            rev_mov_id = f"mov-rev-{secrets.token_hex(4)}"
            canon_receipt_id = f"ret-{intake_id}"
            canon_mov_id = f"mov-lrr-{secrets.token_hex(4)}"
            db.execute(
                """INSERT INTO stock_movements
                   (movement_id, seed_bank_id, lot_id, season_id, event_kind, delta_grams,
                    source_event_id, line_no, counter_entry_movement_id, actor_id,
                    event_date_local, reason_text, provenance, recorded_at_utc)
                   VALUES (?,?,?,NULL,'REVERSAL_CORRECTION',?,?,2,?,?,?,?,'SYNTHETIC_FIXTURE',?);""",
                (rev_mov_id, seed_bank_id, lot_id, -received, f"rev-{intake_id}", stage1_mov_id, actor_id, intake_date_local, f"C05 settlement reclass: {reason}", now),
            )
            db.execute(
                """INSERT INTO stock_movements
                   (movement_id, seed_bank_id, lot_id, season_id, event_kind, delta_grams,
                    source_event_id, line_no, counter_entry_movement_id, actor_id,
                    event_date_local, reason_text, provenance, recorded_at_utc)
                   VALUES (?,?,?,NULL,'LOAN_RETURN_RECEIPT',?,?,1,NULL,?,?,?,'SYNTHETIC_FIXTURE',?);""",
                (canon_mov_id, seed_bank_id, lot_id, accepted_grams, canon_receipt_id, actor_id, intake_date_local, f"C05 quality-accepted return ({linked_test_id}): {reason}", now),
            )
            db.execute(
                """INSERT INTO return_receipts
                   (receipt_id, seed_bank_id, loan_id, incoming_lot_id, receipt_movement_id,
                    return_date_local, received_grams, applied_to_contract_grams, excess_grams,
                    condition_status, is_late, notes, created_at_utc)
                   VALUES (?,?,?,?,?,?,?,?,?,'ACCEPTED_PENDING_TEST',0,?,?);""",
                (canon_receipt_id, seed_bank_id, loan_id, lot_id, canon_mov_id, intake_date_local, accepted_grams, credited, excess, f"C05 linked quality test {linked_test_id}: {reason}", now),
            )
        elif rejected_grams > 0:
            rej_mov_id = f"mov-rej-{secrets.token_hex(4)}"
            db.execute(
                """INSERT INTO stock_movements
                   (movement_id, seed_bank_id, lot_id, season_id, event_kind, delta_grams,
                    source_event_id, line_no, counter_entry_movement_id, actor_id,
                    event_date_local, reason_text, provenance, recorded_at_utc)
                   VALUES (?,?,?,NULL,'PHYSICAL_LOSS',?,?,2,NULL,?,?,?,'SYNTHETIC_FIXTURE',?);""",
                (rej_mov_id, seed_bank_id, lot_id, -rejected_grams, intake_id, actor_id, as_of_date, f"C05 quality rejection ({linked_test_id}): {reason}", now),
            )
        db.execute(
            "UPDATE seed_lots SET quality_test_status=?, distribution_eligibility=? WHERE lot_id=?;",
            (lot_qt, lot_elig, lot_id),
        )
        db.execute("UPDATE loan_issues SET loan_status=? WHERE loan_id=?;", (new_loan_status, loan_id))
        db.execute("UPDATE seed_banks SET global_revision = global_revision + 1 WHERE seed_bank_id=?;", (seed_bank_id,))
        res = {
            "mode": "SYNTHETIC_C05_EXPERIMENT",
            "intakeId": intake_id,
            "loanId": loan_id,
            "intakeStatus": new_status,
            "acceptedGrams": accepted_grams,
            "rejectedGrams": rejected_grams,
            "creditedToContractGrams": credited,
            "excessAcceptedGrams": excess,
            "outstandingObligationGrams": remaining_after,
            "loanStatus": new_loan_status,
            "rejectionMovementId": rej_mov_id,
            "linkedQualityTestId": linked_test_id,
            "returnReceiptId": canon_receipt_id,
        }
        append_verified_audit(
            db,
            audit_id=f"aud-c05-st-{intake_id}",
            seed_bank_id=seed_bank_id,
            actor_id=actor_id,
            actor_role=actor_role,
            action_type="EXP_C05_QUALITY_SETTLEMENT",
            entity_type="exp_c05_return_intakes",
            entity_id=intake_id,
            payload=res,
            timestamp_utc=now,
        )
        db.execute(
            "INSERT INTO idempotency_records VALUES (?,?,?,?,?,?,?);",
            (actor_id, op, idempotency_key, payload_fp, 200, canonical_json(res), now),
        )
        db.commit()
        return res
    except BaseException:
        db.rollback()
        raise


def bpart_cumulative_preview_or_apply(
    db: sqlite3.Connection,
    *,
    seed_bank_id: str,
    season_id: str,
    variety_id: str,
    apply_changes: bool,
    actor_id: str,
    actor_role: str,
    idempotency_key: Optional[str] = None,
    expected_revision: Optional[int] = None,
) -> Dict[str, Any]:
    """Isolated synthetic IA-08 (B-PART) cumulative partial allocation reusing unchanged
    engine/bridge_v04/partial_candidate.solve().
    """
    _require_synthetic_isolated(db)
    var = db.execute(
        "SELECT variety_id, packet_grams_num, enforce_whole_packets, packet_grams_den FROM seed_varieties WHERE variety_id=? AND seed_bank_id=?;",
        (variety_id, seed_bank_id),
    ).fetchone()
    if not var:
        raise DomainIntegrityError("VARIETY_NOT_FOUND", f"Variety {variety_id} not found", 404)

    pol = db.execute(
        "SELECT default_repayment_multiplier_num, default_repayment_multiplier_den FROM bank_policies WHERE seed_bank_id=? AND is_active=1;",
        (seed_bank_id,),
    ).fetchone()
    m_num = int(pol[0]) if pol else 2
    m_den = int(pol[1]) if pol else 1
    pkt_g = (int(var[1]) // int(var[3])) if (var[2] and var[1] and var[3]) else 1
    unit = repayment_compatible_unit(pkt_g, m_num, m_den)

    res_pol = db.execute(
        "SELECT reserve_grams FROM reserve_policies WHERE seed_bank_id=? AND variety_id=? AND season_id=? AND is_active=1;",
        (seed_bank_id, variety_id, season_id),
    ).fetchone()
    reserve_g = int(res_pol[0]) if res_pol else 0

    lots = [
        {
            "lotId": r[0],
            "expiryDateLocal": r[1],
            "eligibleUnreservedGrams": int(r[2]),
        }
        for r in db.execute(
            "SELECT lot_id, expiry_date_local, eligible_unreserved_grams FROM v_lot_physical_balances WHERE seed_bank_id=? AND variety_id=? AND eligible_unreserved_grams > 0 ORDER BY lot_id;",
            (seed_bank_id, variety_id),
        ).fetchall()
    ]

    reqs_raw = db.execute(
        """SELECT request_id, received_order, requested_grams, approved_min_grams, request_status
           FROM seed_requests
           WHERE seed_bank_id=? AND season_id=? AND variety_id=? AND request_status IN ('OPEN', 'FULFILLED_PARTIAL')
           ORDER BY received_order, request_id;""",
        (seed_bank_id, season_id, variety_id),
    ).fetchall()

    reqs_input = []
    for r in reqs_raw:
        already = int(db.execute("SELECT coalesce(sum(issued_grams), 0) FROM loan_issues WHERE request_id=?;", (r[0],)).fetchone()[0])
        if already < int(r[2]):
            reqs_input.append(
                {
                    "requestId": r[0],
                    "receivedOrder": int(r[1]),
                    "originalDemandGrams": int(r[2]),
                    "alreadyIssuedGrams": already,
                    "approvedCumulativeMinGrams": int(r[3] or 0),
                }
            )

    sol = solve_cumulative_bpart(reqs_input, lots, reserve_g, unit=unit)
    cur_rev = int(db.execute("SELECT global_revision FROM seed_banks WHERE seed_bank_id=?;", (seed_bank_id,)).fetchone()[0])

    if not apply_changes:
        return {
            "mode": "SYNTHETIC_B_PART_EXPERIMENT",
            "applied": False,
            "baseRevision": cur_rev,
            "reserveGrams": reserve_g,
            "unitGrams": unit,
            "solution": sol,
        }

    if not idempotency_key:
        raise DomainIntegrityError("MISSING_IDEMPOTENCY_KEY", "Idempotency-Key required for B-PART apply", 400)

    # P10: Check idempotency BEFORE stale-revision rejection
    op_bpart = "EXP_BPART_APPLY"
    bpart_payload_fp = sha256_canonical({
        "seedBankId": seed_bank_id,
        "seasonId": season_id,
        "varietyId": variety_id,
        "expectedRevision": expected_revision,
    })
    existing_bp = db.execute(
        "SELECT payload_sha256, response_body_json FROM idempotency_records WHERE client_id=? AND operation_name=? AND idempotency_key=?;",
        (actor_id, op_bpart, idempotency_key),
    ).fetchone()
    if existing_bp:
        if existing_bp[0] != bpart_payload_fp:
            raise DomainIntegrityError("IDEMPOTENCY_COLLISION", "Idempotency-Key reused with different B-PART payload", 409)
        return json.loads(existing_bp[1])

    if expected_revision is not None and cur_rev != expected_revision:
        raise DomainIntegrityError("STALE_REVISION", f"Expected revision {expected_revision}, current {cur_rev}", 409)
    if sol["status"] == "INFEASIBLE":
        raise DomainIntegrityError("INFEASIBLE_CUMULATIVE_ALLOCATION", "Cumulative allocation is infeasible under reserve/minima")

    op = op_bpart
    payload_fp = bpart_payload_fp
    existing = db.execute(
        "SELECT payload_sha256, response_body_json FROM idempotency_records WHERE client_id=? AND operation_name=? AND idempotency_key=?;",
        (actor_id, op, idempotency_key),
    ).fetchone()
    if existing:
        if existing[0] != payload_fp:
            raise DomainIntegrityError("IDEMPOTENCY_COLLISION", "Idempotency key reused with different payload", 409)
        return json.loads(existing[1])

    as_of = db.execute("SELECT vg_as_of();").fetchone()[0]
    due_season = db.execute(
        "SELECT season_id, local_end_date FROM agricultural_seasons WHERE seed_bank_id=? ORDER BY season_order DESC LIMIT 1;",
        (seed_bank_id,),
    ).fetchone()
    now = utc_now_iso()
    created_loans = []

    db.execute("BEGIN IMMEDIATE;")
    try:
        for asgn in sol["assignments"]:
            g = int(asgn["assignedGrams"])
            if g <= 0:
                continue
            lid = f"loan-bp-{secrets.token_hex(4)}"
            mid = f"mov-bp-{secrets.token_hex(4)}"
            due_g = (g * m_num) // m_den
            db.execute(
                """INSERT INTO stock_movements
                   (movement_id, seed_bank_id, lot_id, season_id, event_kind, delta_grams,
                    source_event_id, line_no, counter_entry_movement_id, actor_id,
                    event_date_local, reason_text, provenance, recorded_at_utc)
                   VALUES (?,?,?,?,'LOAN_ISSUE',?,?,1,NULL,?,?,'B-PART cumulative issuance','SYNTHETIC_FIXTURE',?);""",
                (mid, seed_bank_id, asgn["lotId"], season_id, -g, lid, actor_id, as_of, now),
            )
            db.execute(
                """INSERT INTO loan_issues
                   (loan_id, seed_bank_id, season_id, due_season_id, request_id, lot_id,
                    issue_movement_id, proposal_id, approval_id, issued_grams,
                    contractual_multiplier_num, contractual_multiplier_den, contractual_due_grams,
                    waived_grams, waiver_reason, issue_date_local, due_date_local, loan_status, created_at_utc)
                   VALUES (?,?,?,?,?,?,?,NULL,NULL,?,?,?,?,0,NULL,?,?,'OPEN',?);""",
                (lid, seed_bank_id, season_id, due_season[0], asgn["requestId"], asgn["lotId"], mid, g, m_num, m_den, due_g, as_of, due_season[1], now),
            )
            created_loans.append({"loanId": lid, "requestId": asgn["requestId"], "lotId": asgn["lotId"], "issuedGrams": g, "contractualDueGrams": due_g})

        for ln in sol["lines"]:
            if ln["additionalGrams"] > 0:
                new_st = "FULFILLED_FULL" if ln["remainingGrams"] == 0 else "FULFILLED_PARTIAL"
                db.execute("UPDATE seed_requests SET request_status=? WHERE request_id=?;", (new_st, ln["requestId"]))

        db.execute("UPDATE seed_banks SET global_revision = global_revision + 1 WHERE seed_bank_id=?;", (seed_bank_id,))
        res = {
            "mode": "SYNTHETIC_B_PART_EXPERIMENT",
            "applied": True,
            "newRevision": cur_rev + 1,
            "createdLoans": created_loans,
            "solution": sol,
        }
        append_verified_audit(
            db,
            audit_id=f"aud-bpart-{secrets.token_hex(4)}",
            seed_bank_id=seed_bank_id,
            actor_id=actor_id,
            actor_role=actor_role,
            action_type="EXP_BPART_CUMULATIVE_APPLY",
            entity_type="seed_requests",
            entity_id=variety_id,
            payload={"createdLoanCount": len(created_loans), "newIssueGrams": sol["newIssueGrams"]},
            timestamp_utc=now,
        )
        db.execute(
            "INSERT INTO idempotency_records VALUES (?,?,?,?,?,?,?);",
            (actor_id, op, idempotency_key, payload_fp, 200, canonical_json(res), now),
        )
        db.commit()
        return res
    except BaseException:
        db.rollback()
        raise
