"""VithaiGuard v0.6.0 Operational Consistency, Regeneration Lifecycle, Settings & Migration Routes."""
from __future__ import annotations

import secrets
import sqlite3
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from fastapi import Cookie, FastAPI, Header
from pydantic import BaseModel, StrictInt

from domain_integrity import (
    DomainIntegrityError,
    create_regeneration_reservation_atomic,
    fail_regeneration_atomic,
    harvest_regeneration_atomic,
    post_quality_test_atomic,
    sow_regeneration_atomic,
    update_request_status_guarded,
    verify_ledger_consistency,
    waive_or_settle_loan_guarded,
)
from import_export import preview_import_payload
from migrations import run_candidate_migration_oa_g01


class RegenerationCreateRequest(BaseModel):
    varietyId: str
    sourceLotId: str
    targetSeasonId: str
    reservedGrams: StrictInt
    plotSlotsRequired: StrictInt = 1
    notes: str = "Regeneration commitment"


class RegenerationSowRequest(BaseModel):
    sowDateLocal: str


class RegenerationHarvestRequest(BaseModel):
    harvestEventId: str
    harvestLotCode: str
    harvestedGrams: StrictInt
    harvestDateLocal: str


class RegenerationFailRequest(BaseModel):
    reason: str


class RequestStatusUpdateRequest(BaseModel):
    requestStatus: str


class LoanWaiveSettleRequest(BaseModel):
    waiveGrams: StrictInt = 0
    targetStatus: str
    reason: str = "Coordinator review"


class MigrationRequest(BaseModel):
    confirmCandidateMigration: bool = False


class UnifiedImportPreviewRequest(BaseModel):
    csvText: Optional[str] = None
    xlsxBase64: Optional[str] = None
    templateId: Optional[str] = None


class UnifiedImportCommitRequest(BaseModel):
    csvText: Optional[str] = None
    xlsxBase64: Optional[str] = None
    templateId: Optional[str] = None
    expectedPreviewDigest: str
    expectedRevision: StrictInt
    seasonId: str = "sea-1"


def register_v06_routes(
    app: FastAPI,
    *,
    sec: Any,
    state: Dict[str, Any],
    connect: Callable[..., sqlite3.Connection],
    connect_for_import: Callable[[], sqlite3.Connection],
    err_resp: Callable[..., Any],
) -> None:
    def _wrap_domain(fn):
        try:
            return fn()
        except DomainIntegrityError as exc:
            raise err_resp(exc.status_code, exc.code, exc.message, details=exc.details)
        except sqlite3.OperationalError:
            raise  # a busy database is reported as "try again", not as a broken rule
        except sqlite3.DatabaseError as exc:
            raise err_resp(422, "DB_CONSTRAINT_VIOLATION", "This entry breaks a ledger rule and was not saved.", locale_key="error.ledger_rule", details=str(exc))

    # --- Regeneration Lifecycle (OA-G01, OA-G04, OA-G05, OA-G09, OA-G10) ---
    @app.get("/v1/regeneration/reservations")
    def list_regeneration_reservations(vg_session: Optional[str] = Cookie(default=None)) -> Dict[str, Any]:
        sec.require_session(vg_session, None, ["viewer", "coordinator", "administrator"], require_csrf=False)
        db = connect()
        try:
            rows = [
                dict(r)
                for r in db.execute(
                    "SELECT * FROM regeneration_reservations WHERE seed_bank_id=? ORDER BY created_at_utc DESC;",
                    (state["bank_id"],),
                ).fetchall()
            ]
            return {"reservations": rows}
        finally:
            db.close()

    @app.post("/v1/regeneration/reservations", status_code=201)
    def post_regeneration_reservation(
        payload: RegenerationCreateRequest,
        vg_session: Optional[str] = Cookie(default=None),
        x_vg_csrf: Optional[str] = Header(default=None, alias="X-VG-CSRF"),
    ) -> Dict[str, Any]:
        sess = sec.require_session(vg_session, x_vg_csrf, ["coordinator", "administrator"])
        db = connect()
        try:
            res_id = f"res-{secrets.token_hex(8)}"
            return _wrap_domain(
                lambda: create_regeneration_reservation_atomic(
                    db,
                    reservation_id=res_id,
                    seed_bank_id=state["bank_id"],
                    variety_id=payload.varietyId,
                    source_lot_id=payload.sourceLotId,
                    target_season_id=payload.targetSeasonId,
                    reserved_grams=payload.reservedGrams,
                    plot_slots_required=payload.plotSlotsRequired,
                    recorded_by=sess["actor_id"],
                    actor_role=sess["role"],
                    notes=payload.notes,
                )
            )
        finally:
            db.close()

    @app.post("/v1/regeneration/reservations/{reservation_id}/sow")
    def post_regeneration_sow(
        reservation_id: str,
        payload: RegenerationSowRequest,
        vg_session: Optional[str] = Cookie(default=None),
        x_vg_csrf: Optional[str] = Header(default=None, alias="X-VG-CSRF"),
        idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    ) -> Dict[str, Any]:
        sess = sec.require_session(vg_session, x_vg_csrf, ["coordinator", "administrator"])
        if not idempotency_key:
            raise err_resp(400, "MISSING_IDEMPOTENCY_KEY", "Idempotency-Key header is required")
        db = connect()
        try:
            return _wrap_domain(
                lambda: sow_regeneration_atomic(
                    db,
                    reservation_id=reservation_id,
                    seed_bank_id=state["bank_id"],
                    sow_date_local=payload.sowDateLocal,
                    recorded_by=sess["actor_id"],
                    actor_role=sess["role"],
                    as_of_date=state["decision_date"],
                    idempotency_key=idempotency_key,
                )
            )
        finally:
            db.close()

    @app.post("/v1/regeneration/reservations/{reservation_id}/harvest")
    def post_regeneration_harvest(
        reservation_id: str,
        payload: RegenerationHarvestRequest,
        vg_session: Optional[str] = Cookie(default=None),
        x_vg_csrf: Optional[str] = Header(default=None, alias="X-VG-CSRF"),
        idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    ) -> Dict[str, Any]:
        sess = sec.require_session(vg_session, x_vg_csrf, ["coordinator", "administrator"])
        if not idempotency_key:
            raise err_resp(400, "MISSING_IDEMPOTENCY_KEY", "Idempotency-Key header is required")
        db = connect()
        try:
            return _wrap_domain(
                lambda: harvest_regeneration_atomic(
                    db,
                    reservation_id=reservation_id,
                    seed_bank_id=state["bank_id"],
                    harvest_event_id=payload.harvestEventId,
                    harvest_lot_code=payload.harvestLotCode,
                    harvested_grams=payload.harvestedGrams,
                    harvest_date_local=payload.harvestDateLocal,
                    recorded_by=sess["actor_id"],
                    actor_role=sess["role"],
                    as_of_date=state["decision_date"],
                )
            )
        finally:
            db.close()

    @app.post("/v1/regeneration/reservations/{reservation_id}/fail")
    def post_regeneration_fail(
        reservation_id: str,
        payload: RegenerationFailRequest,
        vg_session: Optional[str] = Cookie(default=None),
        x_vg_csrf: Optional[str] = Header(default=None, alias="X-VG-CSRF"),
    ) -> Dict[str, Any]:
        sess = sec.require_session(vg_session, x_vg_csrf, ["coordinator", "administrator"])
        db = connect()
        try:
            return _wrap_domain(
                lambda: fail_regeneration_atomic(
                    db,
                    reservation_id=reservation_id,
                    seed_bank_id=state["bank_id"],
                    reason=payload.reason,
                    recorded_by=sess["actor_id"],
                    actor_role=sess["role"],
                )
            )
        finally:
            db.close()

    # --- Guarded Request Status (OA-G07) & Loan Settlement/Waiver (OA-G08) ---
    @app.patch("/v1/requests/{request_id}/status")
    def patch_request_status(
        request_id: str,
        payload: RequestStatusUpdateRequest,
        vg_session: Optional[str] = Cookie(default=None),
        x_vg_csrf: Optional[str] = Header(default=None, alias="X-VG-CSRF"),
    ) -> Dict[str, Any]:
        sess = sec.require_session(vg_session, x_vg_csrf, ["coordinator", "administrator"])
        db = connect()
        try:
            return _wrap_domain(
                lambda: update_request_status_guarded(
                    db,
                    request_id=request_id,
                    seed_bank_id=state["bank_id"],
                    new_status=payload.requestStatus,
                    recorded_by=sess["actor_id"],
                    actor_role=sess["role"],
                )
            )
        finally:
            db.close()

    @app.post("/v1/loans/{loan_id}/waive")
    def post_loan_waive_or_settle(
        loan_id: str,
        payload: LoanWaiveSettleRequest,
        vg_session: Optional[str] = Cookie(default=None),
        x_vg_csrf: Optional[str] = Header(default=None, alias="X-VG-CSRF"),
    ) -> Dict[str, Any]:
        sess = sec.require_session(vg_session, x_vg_csrf, ["coordinator", "administrator"])
        db = connect()
        try:
            return _wrap_domain(
                lambda: waive_or_settle_loan_guarded(
                    db,
                    loan_id=loan_id,
                    seed_bank_id=state["bank_id"],
                    waive_grams=payload.waiveGrams,
                    target_status=payload.targetStatus,
                    reason=payload.reason,
                    recorded_by=sess["actor_id"],
                    actor_role=sess["role"],
                )
            )
        finally:
            db.close()

    # --- Audit Chain & Ledger Consistency Verification (OA-G11) ---
    @app.get("/v1/audit/verify")
    def get_audit_verify(vg_session: Optional[str] = Cookie(default=None)) -> Dict[str, Any]:
        sec.require_session(vg_session, None, ["viewer", "coordinator", "administrator"], require_csrf=False)
        db = connect()
        try:
            return verify_ledger_consistency(db)
        finally:
            db.close()

    # --- Application Settings & Policy Blockers ---
    @app.get("/v1/settings")
    def get_settings(vg_session: Optional[str] = Cookie(default=None)) -> Dict[str, Any]:
        sec.require_session(vg_session, None, ["viewer", "coordinator", "administrator"], require_csrf=False)
        db = connect()
        try:
            meta = db.execute("SELECT schema_version, db_mode, timezone_iana FROM db_metadata WHERE singleton_id=1;").fetchone()
            bank = dict(db.execute("SELECT * FROM seed_banks WHERE seed_bank_id=?;", (state["bank_id"],)).fetchone())
            policies = [dict(r) for r in db.execute("SELECT * FROM bank_policies WHERE seed_bank_id=?;", (state["bank_id"],)).fetchall()]
            return {
                "applicationVersion": state["app_version"],
                "engineVersion": "1.0.0-review",
                "schemaVersion": meta[0],
                "dbMode": meta[1],
                "timezoneIana": meta[2],
                "trustedServerDateLocal": state["decision_date"],
                "bank": bank,
                "policies": policies,
                "unapprovedPoliciesBlocked": [
                    {"id": "C05", "scope": "Loan return credit timing", "status": "BLOCKED_PENDING_APPROVAL"},
                    {"id": "C06/B-PART", "scope": "Partial-request continuation fairness denominator", "status": "BLOCKED_PENDING_APPROVAL"},
                    {"id": "C07/B-PLOT", "scope": "Zero-day planting window convention", "status": "BLOCKED_PENDING_APPROVAL"},
                    {"id": "OA-G01", "scope": "Post-sowing FAILED schema migration (0.2.2-candidate-oa-g01)", "status": "CANDIDATE_OPT_IN_ONLY"},
                ],
            }
        finally:
            db.close()

    # --- Explicit Administrator Candidate Migration (OA-G01) ---
    @app.post("/v1/admin/migrate-oa-g01")
    def post_admin_migrate(
        payload: MigrationRequest,
        vg_session: Optional[str] = Cookie(default=None),
        x_vg_csrf: Optional[str] = Header(default=None, alias="X-VG-CSRF"),
    ) -> Dict[str, Any]:
        sec.require_session(vg_session, x_vg_csrf, ["administrator"])
        if not payload.confirmCandidateMigration:
            raise err_resp(400, "MIGRATION_CONFIRMATION_REQUIRED", "confirmCandidateMigration=true is required")
        try:
            return run_candidate_migration_oa_g01(
                state["db_path"],
                backup_dir=state["backup_dir"],
                as_of_date=state["decision_date"],
            )
        except ValueError as exc:
            raise err_resp(422, "MIGRATION_REJECTED", str(exc))

    register_v07_experimental_routes(app, sec=sec, state=state, connect=connect, err_resp=err_resp)


# === Isolated Synthetic Experimental Routes (C05 IA-07 & B-PART IA-08) ===
class ExpC05IntakeRequest(BaseModel):
    loanId: str
    receivedGrams: StrictInt
    intakeDateLocal: str
    reason: str = "Synthetic return intake"


class ExpC05ResolveRequest(BaseModel):
    acceptedGrams: StrictInt
    rejectedGrams: StrictInt
    qualityTestId: Optional[str] = None
    reason: str = "Quality assessment resolution"


class ExpBPartRequest(BaseModel):
    seasonId: str = "sea-1"
    varietyId: str = "var-1"
    expectedRevision: Optional[StrictInt] = None


def register_v07_experimental_routes(
    app: FastAPI,
    *,
    sec: Any,
    state: Dict[str, Any],
    connect: Callable[..., sqlite3.Connection],
    err_resp: Callable[..., Any],
) -> None:
    from experimental_policies import (
        bpart_cumulative_preview_or_apply,
        c05_record_physical_intake,
        c05_resolve_quality_settlement,
    )

    def _require_exp_header(hdr: Optional[str], expected: str) -> None:
        if hdr != expected:
            raise err_resp(
                403,
                "UNAPPROVED_EXPERIMENTAL_POLICY_HEADER_REQUIRED",
                f"Explicit opt-in header X-VG-EXPERIMENTAL-POLICY: {expected} required (unapproved synthetic experiment only).",
            )

    @app.post("/v1/experimental/c05/intake", status_code=201)
    def exp_c05_intake(
        payload: ExpC05IntakeRequest,
        vg_session: Optional[str] = Cookie(default=None),
        x_vg_csrf: Optional[str] = Header(default=None, alias="X-VG-CSRF"),
        idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
        x_exp: Optional[str] = Header(default=None, alias="X-VG-EXPERIMENTAL-POLICY"),
    ) -> Dict[str, Any]:
        _require_exp_header(x_exp, "C05-SYNTHETIC-ONLY")
        sess = sec.require_session(vg_session, x_vg_csrf, ["coordinator", "administrator"])
        if not idempotency_key:
            raise err_resp(400, "MISSING_IDEMPOTENCY_KEY", "Idempotency-Key header is required")
        db = connect()
        try:
            return c05_record_physical_intake(
                db,
                seed_bank_id=state["bank_id"],
                loan_id=payload.loanId,
                received_grams=payload.receivedGrams,
                intake_date_local=payload.intakeDateLocal,
                reason=payload.reason,
                actor_id=sess["actor_id"],
                actor_role=sess["role"],
                idempotency_key=idempotency_key,
                as_of_date=state["decision_date"],
            )
        except DomainIntegrityError as exc:
            raise err_resp(exc.status_code, exc.code, exc.message, details=exc.details)
        finally:
            db.close()

    @app.post("/v1/experimental/c05/intakes/{intake_id}/resolve")
    def exp_c05_resolve(
        intake_id: str,
        payload: ExpC05ResolveRequest,
        vg_session: Optional[str] = Cookie(default=None),
        x_vg_csrf: Optional[str] = Header(default=None, alias="X-VG-CSRF"),
        idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
        x_exp: Optional[str] = Header(default=None, alias="X-VG-EXPERIMENTAL-POLICY"),
    ) -> Dict[str, Any]:
        _require_exp_header(x_exp, "C05-SYNTHETIC-ONLY")
        sess = sec.require_session(vg_session, x_vg_csrf, ["coordinator", "administrator"])
        if not idempotency_key:
            raise err_resp(400, "MISSING_IDEMPOTENCY_KEY", "Idempotency-Key header is required")
        db = connect()
        try:
            return c05_resolve_quality_settlement(
                db,
                seed_bank_id=state["bank_id"],
                intake_id=intake_id,
                accepted_grams=payload.acceptedGrams,
                rejected_grams=payload.rejectedGrams,
                quality_test_id=payload.qualityTestId,
                reason=payload.reason,
                actor_id=sess["actor_id"],
                actor_role=sess["role"],
                idempotency_key=idempotency_key,
            )
        except DomainIntegrityError as exc:
            raise err_resp(exc.status_code, exc.code, exc.message, details=exc.details)
        finally:
            db.close()

    @app.post("/v1/experimental/b-part/preview")
    def exp_bpart_preview(
        payload: ExpBPartRequest,
        vg_session: Optional[str] = Cookie(default=None),
        x_vg_csrf: Optional[str] = Header(default=None, alias="X-VG-CSRF"),
        x_exp: Optional[str] = Header(default=None, alias="X-VG-EXPERIMENTAL-POLICY"),
    ) -> Dict[str, Any]:
        _require_exp_header(x_exp, "B-PART-SYNTHETIC-ONLY")
        sess = sec.require_session(vg_session, x_vg_csrf, ["viewer", "coordinator", "administrator"])
        db = connect()
        try:
            return bpart_cumulative_preview_or_apply(
                db,
                seed_bank_id=state["bank_id"],
                season_id=payload.seasonId,
                variety_id=payload.varietyId,
                apply_changes=False,
                actor_id=sess["actor_id"],
                actor_role=sess["role"],
            )
        except DomainIntegrityError as exc:
            raise err_resp(exc.status_code, exc.code, exc.message, details=exc.details)
        finally:
            db.close()

    @app.post("/v1/experimental/b-part/apply")
    def exp_bpart_apply(
        payload: ExpBPartRequest,
        vg_session: Optional[str] = Cookie(default=None),
        x_vg_csrf: Optional[str] = Header(default=None, alias="X-VG-CSRF"),
        idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
        x_exp: Optional[str] = Header(default=None, alias="X-VG-EXPERIMENTAL-POLICY"),
    ) -> Dict[str, Any]:
        _require_exp_header(x_exp, "B-PART-SYNTHETIC-ONLY")
        sess = sec.require_session(vg_session, x_vg_csrf, ["coordinator", "administrator"])
        db = connect()
        try:
            return bpart_cumulative_preview_or_apply(
                db,
                seed_bank_id=state["bank_id"],
                season_id=payload.seasonId,
                variety_id=payload.varietyId,
                apply_changes=True,
                actor_id=sess["actor_id"],
                actor_role=sess["role"],
                idempotency_key=idempotency_key,
                expected_revision=payload.expectedRevision,
            )
        except DomainIntegrityError as exc:
            raise err_resp(exc.status_code, exc.code, exc.message, details=exc.details)
        finally:
            db.close()
