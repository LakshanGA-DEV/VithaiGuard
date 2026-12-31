"""
VithaiGuard Integrated FastAPI Application Candidate (v0.9.4)
Connects:
  - Authoritative Neon v0.2.1 SQLite DDL (20 tables, 128 triggers)
  - Verified Independent Integration Bridge v0.4 (ledger_bridge, engine_boundary, bridge_semantics)
  - Unchanged Astra 1.0.0-review M1-M4 Mathematical Reference Engine
  - Hardened Local Security (IA-L01..IA-L05, zero default credentials, loopback Host/Origin, CSRF, session expiry)
  - Bounded CSV Import/Export (IA-12 provenance isolation) & Staged Backup/Restore Recovery
  - Pydantic 2 native (with transparent Pydantic 1.x fallback for offline sandbox)
"""
from __future__ import annotations
from datetime import date

import hashlib
import json
import os
import secrets
import sqlite3
import sys
import tempfile
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import pydantic
from fastapi import Cookie, FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, StrictInt, Field

# Add Integration Bridge v0.4 and backend modules to sys.path
CAND_ROOT = Path(__file__).resolve().parent.parent
BRIDGE_DIR = CAND_ROOT / "engine" / "bridge_v04"
FRONTEND_REACT_DIST = CAND_ROOT / "frontend" / "dist_react"
FRONTEND_STATIC_FALLBACK = CAND_ROOT / "frontend" / "static_fallback"
LOCALE_DIR = CAND_ROOT / "localization"

for p in (str(BRIDGE_DIR), str(BRIDGE_DIR / "tests"), str(Path(__file__).resolve().parent)):
    if p not in sys.path:
        sys.path.insert(0, p)

from engine_boundary import EngineTimeout  # noqa: E402
from fixtures import AS_OF, BANK, DUE, SEASON, VAR, fixture as seed_bridge_fixture  # noqa: E402
from import_export import (  # noqa: E402
    export_inventory_csv,
    preview_import_payload,
)
from domain_integrity import (  # noqa: E402
    DISALLOWED_DIRECT_ADJUSTMENT_KINDS,
    DomainIntegrityError,
    insert_quality_test,
    post_quality_test_atomic,
)
from v06_routes import (  # noqa: E402
    UnifiedImportCommitRequest,
    UnifiedImportPreviewRequest,
    register_v06_routes,
)
from seed_care import register_seed_care_routes  # noqa: E402
from ledger_bridge import (  # noqa: E402
    Actor,
    ContractError,
    StaleProposal,
    append_audit,
    apply_allocation,
    bank_state,
    conservation_preview,
    draft_allocation,
    open_db,
    reserve_preview,
    simulation_preview,
    transaction,
)
from recovery import (  # noqa: E402
    apply_restore_guarded,
    create_verified_backup,
    verify_backup_staged,
)
from demo_fixtures import seed_nonpacket_m1_demo_fixture
from security import SECURITY_HEADERS, SecurityManager, apply_security_headers  # noqa: E402

PYDANTIC_V2 = pydantic.VERSION.startswith("2.")
if PYDANTIC_V2:
    from pydantic import ValidationInfo, field_validator, model_validator

    def str_field(default: Any = ..., pattern: Optional[str] = None) -> Any:
        return Field(default, pattern=pattern)

    def query_pattern(default: Any = None, pattern: Optional[str] = None) -> Any:
        return Query(default=default, pattern=pattern)

    def dump_model(m: BaseModel) -> Dict[str, Any]:
        return m.model_dump()
else:
    from pydantic import root_validator, validator

    def str_field(default: Any = ..., pattern: Optional[str] = None) -> Any:
        return Field(default, regex=pattern)

    def query_pattern(default: Any = None, pattern: Optional[str] = None) -> Any:
        return Query(default=default, regex=pattern)

    def dump_model(m: BaseModel) -> Dict[str, Any]:
        return m.dict()


APP_VERSION = "0.9.4-synthetic-candidate"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# Largest single quantity accepted (1,000 tonnes). Keeps every sum far inside SQLite's 64-bit integers.
MAX_QUANTITY = 10**9


def enforce_strict_int(v: Any, field_name: str) -> int:
    if isinstance(v, bool) or not isinstance(v, int):
        raise ValueError(f"IA-N01: {field_name} must be a strict integer (got {type(v).__name__})")
    if abs(v) > MAX_QUANTITY:
        raise ValueError(f"{field_name} must not exceed {MAX_QUANTITY}")
    return v


def normalize_nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text.strip())


def err_resp(status: int, code: str, message: str, locale_key: Optional[str] = None, details: Any = None) -> HTTPException:
    return HTTPException(
        status_code=status,
        detail={
            "errorCode": code,
            "message": message,
            "localeKey": locale_key or f"error.{code.lower()}",
            "details": details,
        },
    )


# Database and engine messages are written for developers. Each known one gets a short message that
# says what to do; `localeKey` lets the interface show it in Tamil. The original text stays in `details`.
INTEGRITY_HINTS = (
    ("seed_lots.lot_code", "duplicate_lot_code", "This lot code is already used. Choose another one."),
    ("seed_varieties.variety_code", "duplicate_variety_code", "This variety code is already used. Choose another one."),
    ("duplicate identity", "duplicate_record", "A record with this ID already exists."),
    ("ERR_NEGATIVE_INVENTORY", "not_enough_stock", "There is not that much seed in this lot."),
    ("review commitments after", "seed_already_committed", "This seed is set aside for growing or for the reserve, so it cannot be taken off."),
    ("bank mismatch", "unknown_reference", "The chosen variety, lot or season was not found."),
    ("FOREIGN KEY", "unknown_reference", "The chosen variety, lot or season was not found."),
    ("invalid reversal", "invalid_reversal", "The correction does not match the entry it should correct."),
    ("anonymous_group_code", "group_code_short", "The farmer or group code needs at least 2 characters."),
    ("name_en", "name_short", "The English name needs at least 2 characters."),
    ("expiry_date_local >", "expiry_before_intake", "The best-before date must be after the date the seed arrived."),
    ("reason_text", "reason_short", "Please write a reason of at least 3 characters."),
    ("rationale", "reason_short", "Please write a longer reason."),
)
CONTRACT_HINTS = (
    ("active reserve policy", "reserve_not_set", "No reserve is set for this variety. An administrator can set it under Planning, step 1."),
    ("target season reserve", "reserve_not_set", "No reserve is set for this variety. An administrator can set it under Planning, step 1."),
    ("active quality/conservation policy", "no_quality_rule", "This variety has no approved germination rule yet."),
    ("active criteria", "no_quality_rule", "This variety has no approved germination rule yet."),
    ("partial-request continuation", "partial_request_open", "A partly filled request for this variety is still open. Close it in the request list, then try again."),
    ("decision date outside active season", "outside_season", "Today's date is outside the active season."),
    ("future ledger movement", "date_before_records", "There are records after this date, so the past view is not available."),
    ("zero allocation requires", "nothing_to_give", "There is no seed to give out, so there is nothing to approve."),
    ("commitment deficit", "seed_already_committed", "More seed is set aside for growing than is usable. Review it first."),
    ("lacks explicit season", "season_missing", "The coming seasons are not set up yet."),
)


def _match_hint(text: str, hints: Any) -> Optional[Any]:
    return next(((key, msg) for needle, key, msg in hints if needle in text), None)


def integrity_err(exc: Exception) -> HTTPException:
    key, msg = _match_hint(str(exc), INTEGRITY_HINTS) or ("ledger_rule", "This entry breaks a ledger rule and was not saved.")
    return err_resp(400, "DB_INTEGRITY_ERROR", msg, locale_key=f"error.{key}", details=str(exc))


def contract_err(code: str, exc: Exception, status: int = 422) -> HTTPException:
    hint = _match_hint(str(exc), CONTRACT_HINTS)
    if hint is None:
        return err_resp(status, code, str(exc))
    return err_resp(status, code, hint[1], locale_key=f"error.{hint[0]}", details=str(exc))


def require_local_date(value: str, field_name: str, latest: Optional[str] = None) -> str:
    """Real calendar date and, when `latest` is given, not after it."""
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        raise err_resp(422, "INVALID_CALENDAR_DATE", f"'{value}' is not a real calendar date.", details=field_name)
    if latest is not None and parsed > date.fromisoformat(latest):
        raise err_resp(422, "FUTURE_DATE_REJECTED", f"The date cannot be after {latest}.", details=field_name)
    return value


def require_text(value: str, field_name: str, max_len: int = 80) -> str:
    text = normalize_nfc(value)
    if not text or len(text) > max_len:
        raise err_resp(422, "INVALID_TEXT", f"{field_name} must have 1 to {max_len} characters.", details=field_name)
    return text


# --- Typed Request Models ---
class ExchangeRequest(BaseModel):
    launcherToken: str


class BootstrapCredentialsRequest(BaseModel):
    coordinatorCredential: str
    adminCredential: str


class UnlockRequest(BaseModel):
    role: str = str_field(..., pattern="^(coordinator|administrator)$")
    credential: str


class VarietyCreateRequest(BaseModel):
    varietyId: str
    varietyCode: str
    cropType: str = "PADDY"
    nameEn: str
    nameTa: str
    enforceWholePackets: bool = False
    packetGramsNum: Optional[Any] = None
    packetGramsDen: Optional[Any] = None

    if PYDANTIC_V2:
        @field_validator("packetGramsNum", "packetGramsDen")
        @classmethod
        def _v_pkt(cls, v: Any, info: ValidationInfo) -> Optional[int]:
            return None if v is None else enforce_strict_int(v, info.field_name or "packet")
    else:
        @validator("packetGramsNum", "packetGramsDen")
        def _v_pkt(cls, v: Any, field: Any) -> Optional[int]:
            return None if v is None else enforce_strict_int(v, field.name)


class ReceiptCreateRequest(BaseModel):
    varietyId: str
    lotCode: str
    grams: Any
    intakeDateLocal: str = str_field(..., pattern="^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
    expiryDateLocal: Optional[str] = str_field(default=None, pattern="^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
    provenance: str = "SYNTHETIC_FIXTURE"

    if PYDANTIC_V2:
        @field_validator("grams")
        @classmethod
        def _v_grams(cls, v: Any) -> int:
            g = enforce_strict_int(v, "grams")
            if g <= 0:
                raise ValueError("grams must be > 0")
            return g
    else:
        @validator("grams")
        def _v_grams(cls, v: Any) -> int:
            g = enforce_strict_int(v, "grams")
            if g <= 0:
                raise ValueError("grams must be > 0")
            return g


def check_moisture(v: Any) -> None:
    """A number above 0 and at most 40; `true`, text and NaN are not measurements."""
    if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 < v <= 40):
        raise ValueError("moisturePct must be a number above 0 and at most 40")


class QualityTestCreateRequest(BaseModel):
    lotId: str
    testDateLocal: str = str_field(..., pattern="^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
    testMethod: str = str_field("RAG_DOLL_CLOTH", pattern="^(RAG_DOLL_CLOTH|SAND_TRAY|BLOTTING_PAPER|LAB_CERTIFIED|OTHER)$")
    testedSeedCount: Any
    germinatedSeedCount: Any
    destructiveSampleGrams: Any = 0
    moisturePct: Optional[Any] = None
    verdict: Optional[str] = None

    if PYDANTIC_V2:
        @field_validator("testedSeedCount", "germinatedSeedCount", "destructiveSampleGrams")
        @classmethod
        def _v_ints(cls, v: Any, info: ValidationInfo) -> int:
            return enforce_strict_int(v, info.field_name or "field")

        @model_validator(mode="after")
        def _v_bounds(self) -> "QualityTestCreateRequest":
            if self.testedSeedCount <= 0:
                raise ValueError("IA-L04: testedSeedCount must be > 0")
            if self.germinatedSeedCount < 0 or self.germinatedSeedCount > self.testedSeedCount:
                raise ValueError("IA-L04: germinatedSeedCount must satisfy 0 <= germinatedSeedCount <= testedSeedCount")
            if self.destructiveSampleGrams < 0:
                raise ValueError("IA-L04: destructiveSampleGrams must be >= 0")
            check_moisture(self.moisturePct)
            return self
    else:
        @validator("testedSeedCount", "germinatedSeedCount", "destructiveSampleGrams")
        def _v_ints(cls, v: Any, field: Any) -> int:
            return enforce_strict_int(v, field.name)

        @root_validator
        def _v_bounds(cls, values: Dict[str, Any]) -> Dict[str, Any]:
            t, g, s = values.get("testedSeedCount"), values.get("germinatedSeedCount"), values.get("destructiveSampleGrams")
            if isinstance(t, int) and t <= 0:
                raise ValueError("IA-L04: testedSeedCount must be > 0")
            if isinstance(t, int) and isinstance(g, int) and (g < 0 or g > t):
                raise ValueError("IA-L04: germinatedSeedCount must satisfy 0 <= germinatedSeedCount <= testedSeedCount")
            if isinstance(s, int) and s < 0:
                raise ValueError("IA-L04: destructiveSampleGrams must be >= 0")
            check_moisture(values.get("moisturePct"))
            return values


class SeedRequestCreate(BaseModel):
    seasonId: str = SEASON
    varietyId: str = VAR
    anonymousGroupCode: str
    requestedGrams: Any
    approvedMinGrams: Any = 0
    requestDateLocal: str = str_field(AS_OF, pattern="^[0-9]{4}-[0-9]{2}-[0-9]{2}$")

    if PYDANTIC_V2:
        @field_validator("requestedGrams", "approvedMinGrams")
        @classmethod
        def _v_ints(cls, v: Any, info: ValidationInfo) -> int:
            return enforce_strict_int(v, info.field_name or "field")

        @model_validator(mode="after")
        def _v_bounds(self) -> "SeedRequestCreate":
            if self.requestedGrams <= 0:
                raise ValueError("requestedGrams must be > 0")
            if self.approvedMinGrams < 0 or self.approvedMinGrams > self.requestedGrams:
                raise ValueError("approvedMinGrams must satisfy 0 <= approvedMinGrams <= requestedGrams")
            return self
    else:
        @validator("requestedGrams", "approvedMinGrams")
        def _v_ints(cls, v: Any, field: Any) -> int:
            return enforce_strict_int(v, field.name)

        @root_validator
        def _v_bounds(cls, values: Dict[str, Any]) -> Dict[str, Any]:
            r, m = values.get("requestedGrams"), values.get("approvedMinGrams")
            if isinstance(r, int) and r <= 0:
                raise ValueError("requestedGrams must be > 0")
            if isinstance(r, int) and isinstance(m, int) and (m < 0 or m > r):
                raise ValueError("approvedMinGrams must satisfy 0 <= approvedMinGrams <= requestedGrams")
            return values


class ReservePolicyCreate(BaseModel):
    varietyId: str = VAR
    seasonId: str = SEASON
    reserveGrams: Any
    rationale: str = "Coordinator updated fixed reserve floor"

    if PYDANTIC_V2:
        @field_validator("reserveGrams")
        @classmethod
        def _v_res(cls, v: Any) -> int:
            g = enforce_strict_int(v, "reserveGrams")
            if g < 0:
                raise ValueError("reserveGrams must be >= 0")
            return g
    else:
        @validator("reserveGrams")
        def _v_res(cls, v: Any) -> int:
            g = enforce_strict_int(v, "reserveGrams")
            if g < 0:
                raise ValueError("reserveGrams must be >= 0")
            return g


class AdjustmentCreateRequest(BaseModel):
    lotId: str
    seasonId: str = SEASON
    eventKind: str = str_field(..., pattern="^(PHYSICAL_LOSS|REVERSAL_CORRECTION)$")
    deltaGrams: Any
    counterEntryMovementId: Optional[str] = None
    reasonText: str = "Operational inspection"

    if PYDANTIC_V2:
        @field_validator("deltaGrams")
        @classmethod
        def _v_delta(cls, v: Any) -> int:
            return enforce_strict_int(v, "deltaGrams")
    else:
        @validator("deltaGrams")
        def _v_delta(cls, v: Any) -> int:
            return enforce_strict_int(v, "deltaGrams")


class AllocationDraftRequest(BaseModel):
    seasonId: str = SEASON
    varietyId: str = VAR
    dueSeasonId: str = DUE
    objective: str = str_field("MAX_MIN", pattern="^(MAX_MIN|PROPORTIONAL)$")


class AllocationApproveRequest(BaseModel):
    expectedRevision: Any
    reason: str = "Coordinator reviewed and approved allocation"

    if PYDANTIC_V2:
        @field_validator("expectedRevision")
        @classmethod
        def _v_rev(cls, v: Any) -> int:
            return enforce_strict_int(v, "expectedRevision")
    else:
        @validator("expectedRevision")
        def _v_rev(cls, v: Any) -> int:
            return enforce_strict_int(v, "expectedRevision")


class SimulationPreviewRequest(BaseModel):
    seasonId: str = SEASON
    varietyId: str = VAR
    scenario: Dict[str, Any]
    openingReceiptsInTransit: Any = False


class ConservationPreviewRequest(BaseModel):
    targetSeasonId: str = SEASON
    sources: Dict[str, Dict[str, Any]]
    netPlotSlots: Any = 2

    if PYDANTIC_V2:
        @field_validator("netPlotSlots")
        @classmethod
        def _v_slots(cls, v: Any) -> int:
            s = enforce_strict_int(v, "netPlotSlots")
            if s < 0:
                raise ValueError("netPlotSlots must be >= 0")
            return s
    else:
        @validator("netPlotSlots")
        def _v_slots(cls, v: Any) -> int:
            s = enforce_strict_int(v, "netPlotSlots")
            if s < 0:
                raise ValueError("netPlotSlots must be >= 0")
            return s


class CsvImportPreviewRequest(BaseModel):
    csvText: str


class CsvImportCommitRequest(BaseModel):
    csvText: str
    expectedPreviewDigest: str
    expectedRevision: Any
    seasonId: str = SEASON

    if PYDANTIC_V2:
        @field_validator("expectedRevision")
        @classmethod
        def _v_rev(cls, v: Any) -> int:
            return enforce_strict_int(v, "expectedRevision")
    else:
        @validator("expectedRevision")
        def _v_rev(cls, v: Any) -> int:
            return enforce_strict_int(v, "expectedRevision")


class RestoreVerifyRequest(BaseModel):
    backupPath: str
    expectedSha256: str


class RestoreApplyRequest(BaseModel):
    backupPath: str
    expectedSha256: str
    confirmOverwriteLiveDb: bool = False


def create_app(
    *,
    db_path: Optional[Path] = None,
    seed_synthetic: bool = True,
    decision_date: str = AS_OF,
    bank_id: str = BANK,
    backup_dir: Optional[Path] = None,
    allow_testserver: bool = False,
    session_ttl_seconds: int = 3600,
    coordinator_credential: Optional[str] = None,
    admin_credential: Optional[str] = None,
    demo_profile: str = "default",
    enforce_loss_only_reversals: bool = False,
    launcher_token_ttl_seconds: Optional[float] = None,
    force_static_fallback: bool = False,
) -> FastAPI:
    # force_static_fallback lets tests exercise the no-build UI even when a React build exists.
    use_react_ui = (not force_static_fallback) and (FRONTEND_REACT_DIST / "index.html").exists()
    app = FastAPI(title="VithaiGuard Integrated Application Candidate", version=APP_VERSION)

    if db_path is None:
        tmp = Path(tempfile.mkdtemp(prefix="vg_cand_"))
        db_path = tmp / "vithaiguard_synthetic.sqlite3"
    if backup_dir is None:
        backup_dir = db_path.parent / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)

    effective_demo_profile = demo_profile
    if not db_path.exists():
        if seed_synthetic:
            if demo_profile == "m1-nonpacket-demo":
                seed_nonpacket_m1_demo_fixture(db_path, as_of=decision_date)
            else:
                db_init = seed_bridge_fixture(str(db_path), packet=True, reserve=2000, second_lot=True, opening_g=8000, held_g=2000)
                db_init.close()
        else:
            db_init = open_db(str(db_path), decision_date, initialize=True)
            db_init.close()
    else:
        # F02: Derive actual persisted profile from existing DB; never silently mutate or misreport
        chk = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        try:
            vrows = chk.execute("SELECT enforce_whole_packets FROM seed_varieties;").fetchall()
            if vrows:
                persisted_profile = "default" if any(int(r[0]) == 1 for r in vrows) else "m1-nonpacket-demo"
                if demo_profile != persisted_profile:
                    if demo_profile == "m1-nonpacket-demo":
                        raise ValueError(
                            f"DEMO_PROFILE_DB_MISMATCH: requested 'm1-nonpacket-demo' but existing database at {db_path} has enforce_whole_packets=1 ('default'). Use an isolated --data-dir."
                        )
                    effective_demo_profile = persisted_profile
        finally:
            chk.close()

    sec = SecurityManager(
        session_ttl_seconds=session_ttl_seconds,
        allow_testserver=allow_testserver,
        coordinator_credential=coordinator_credential,
        admin_credential=admin_credential,
        launcher_token_ttl_seconds=launcher_token_ttl_seconds,
    )

    state: Dict[str, Any] = {
        "db_path": db_path,
        "backup_dir": backup_dir,
        "decision_date": decision_date,
        "demo_profile": effective_demo_profile,
        "enforce_loss_only_reversals": enforce_loss_only_reversals,
        "app_version": APP_VERSION,
        "ui_mode": "compiled-react" if use_react_ui else "static-fallback",
        "bank_id": bank_id,
        "security": sec,
        "started_at_utc": utc_now_iso(),
        "restore_epoch": 0,
    }
    app.state.vg = state

    def connect(as_of: Optional[str] = None) -> sqlite3.Connection:
        # IA-L02: Per-connection read-only decision date via vg_as_of(); never mutates DB
        eff = as_of or state["decision_date"]
        try:
            return open_db(str(state["db_path"]), eff, initialize=False)
        except Exception:
            conn = sqlite3.connect(str(state["db_path"]), isolation_level=None)
            conn.row_factory = sqlite3.Row
            conn.create_function("vg_as_of", 0, lambda: eff)
            conn.execute("PRAGMA foreign_keys = ON;")
            conn.execute("PRAGMA recursive_triggers = ON;")
            return conn

    def connect_for_import() -> sqlite3.Connection:
        c = sqlite3.connect(str(state["db_path"]), timeout=10.0, isolation_level=None)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys = ON;")
        c.execute("PRAGMA recursive_triggers = ON;")
        c.create_function("vg_as_of", 0, lambda: state["decision_date"])
        return c

    @app.middleware("http")
    async def loopback_security_middleware(request: Request, call_next: Any) -> Response:
        err = sec.check_host_and_origin(request)
        if err is not None:
            rejected = JSONResponse(status_code=403, content={"detail": err})
            apply_security_headers(rejected.headers)
            return rejected
        ctype = (request.headers.get("content-type") or "").lower()
        if request.method in ("POST", "PUT", "PATCH") and "multipart/form-data" in ctype:
            return JSONResponse(
                status_code=415,
                content={
                    "detail": {
                        "code": "UNSUPPORTED_MEDIA_TYPE",
                        "message": "Multipart uploads are not supported on JSON endpoints; submit JSON with csvText or xlsxBase64.",
                    }
                },
                headers=dict(SECURITY_HEADERS),
            )
        response = await call_next(request)
        apply_security_headers(response.headers)
        return response

    # Safety net: an unexpected ledger or engine refusal is reported as one, never as a bare server error.
    def _as_response(exc: HTTPException) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    @app.exception_handler(RequestValidationError)
    async def on_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        try:
            return await request_validation_exception_handler(request, exc)
        except ValueError:
            # The refusal repeats what was sent; NaN or broken Unicode in it cannot be written as JSON.
            return JSONResponse(status_code=422, content={"detail": [
                {"type": e["type"], "loc": [str(x).encode("ascii", "replace").decode() for x in e["loc"]], "msg": "This value is not valid."}
                for e in exc.errors()
            ]})

    @app.exception_handler(sqlite3.IntegrityError)
    async def on_integrity_error(_request: Request, exc: sqlite3.IntegrityError) -> JSONResponse:
        return _as_response(integrity_err(exc))

    @app.exception_handler(sqlite3.OperationalError)
    async def on_operational_error(_request: Request, exc: sqlite3.OperationalError) -> JSONResponse:
        busy = "locked" in str(exc) or "busy" in str(exc)
        return _as_response(
            err_resp(503, "DB_BUSY", "The records are busy. Please try again in a moment.")
            if busy
            else err_resp(500, "DB_UNAVAILABLE", "The records could not be opened.", details=str(exc))
        )

    @app.exception_handler(ContractError)
    async def on_contract_error(_request: Request, exc: ContractError) -> JSONResponse:
        return _as_response(contract_err("CONTRACT_OR_POLICY_REJECTED", exc))

    @app.get("/v1/health")
    def health(response: Response, vg_session: Optional[str] = Cookie(default=None)) -> Dict[str, Any]:
        response.headers["Cache-Control"] = "no-store"
        response.headers["Vary"] = "Cookie"
        db = connect()
        try:
            meta = db.execute("SELECT schema_version, db_mode FROM db_metadata WHERE singleton_id=1;").fetchone()
            bank = db.execute("SELECT seed_bank_id, created_at_utc FROM seed_banks LIMIT 1;").fetchone()
            active = sec.peek_session(vg_session)
            try:
                db_ino = state["db_path"].stat().st_ino
            except OSError:
                db_ino = 0
            bank_ts = bank["created_at_utc"] if bank else "unknown"
            workspace_epoch = f"{bank_ts}:ino{db_ino}:r{state['restore_epoch']}"
            return {
                "status": "ok",
                "applicationVersion": APP_VERSION,
                "schemaVersion": meta["schema_version"],
                "dbMode": meta["db_mode"],
                "engineVersion": "astra-1.0.0-review",
                "bridgeVersion": "0.4",
                "pydanticVersion": pydantic.VERSION,
                "credentialsConfigured": sec.has_credentials_configured(),
                "authenticated": active is not None,
                "sessionRole": active["role"] if active else "unauthenticated",
                "csrfToken": active["csrfToken"] if active else None,
                "actorId": active["actorId"] if active else None,
                "seedBankId": bank["seed_bank_id"] if bank else "bank-1",
                "workspaceEpoch": workspace_epoch,
                "syntheticOnlyCandidate": True,
                "demoProfile": state["demo_profile"],
                "persistedPacketEnforcement": state["demo_profile"] != "m1-nonpacket-demo",
                "uiMode": state["ui_mode"],
                "timestampUtc": utc_now_iso(),
            }
        finally:
            db.close()

    @app.get("/v1/locales/{lang}")
    def get_locale(lang: str) -> Dict[str, Any]:
        if lang not in ("en", "ta"):
            raise err_resp(404, "UNSUPPORTED_LOCALE", f"Unsupported locale '{lang}'")
        return json.loads((LOCALE_DIR / f"{lang}.json").read_text(encoding="utf-8"))

    # --- Security & Authentication ---
    @app.post("/v1/auth/exchange")
    def auth_exchange(payload: ExchangeRequest, response: Response) -> Dict[str, Any]:
        res = sec.exchange_launcher_token(payload.launcherToken)
        response.set_cookie("vg_session", res["sid"], httponly=True, samesite="strict", path="/")
        return {"role": res["role"], "csrfToken": res["csrfToken"], "credentialsConfigured": sec.has_credentials_configured()}

    @app.post("/v1/auth/bootstrap-credentials", status_code=201)
    def bootstrap_credentials(
        payload: BootstrapCredentialsRequest,
        vg_session: Optional[str] = Cookie(default=None),
        x_vg_csrf: Optional[str] = Header(default=None, alias="X-VG-CSRF"),
    ) -> Dict[str, Any]:
        sec.require_session(vg_session, x_vg_csrf, ["viewer", "coordinator", "administrator"])
        sec.bootstrap_credentials(payload.coordinatorCredential, payload.adminCredential)
        return {"status": "CREDENTIALS_INITIALIZED"}

    @app.post("/v1/auth/unlock")
    def auth_unlock(
        payload: UnlockRequest,
        vg_session: Optional[str] = Cookie(default=None),
        x_vg_csrf: Optional[str] = Header(default=None, alias="X-VG-CSRF"),
    ) -> Dict[str, Any]:
        sess = sec.require_session(vg_session, x_vg_csrf, ["viewer", "coordinator", "administrator"])
        return sec.unlock_role(sess, payload.role, payload.credential)

    @app.post("/v1/auth/logout")
    def auth_logout(
        response: Response,
        vg_session: Optional[str] = Cookie(default=None),
        x_vg_csrf: Optional[str] = Header(default=None, alias="X-VG-CSRF"),
    ) -> Dict[str, Any]:
        sec.require_session(vg_session, x_vg_csrf, ["viewer", "coordinator", "administrator"])
        sec.revoke_session(vg_session)
        response.delete_cookie("vg_session", path="/")
        return {"status": "LOGGED_OUT"}

    # --- Operational Snapshot & Analytics (IA-L01 Protected, IA-L02 Strictly Read-Only) ---
    @app.get("/v1/snapshot")
    def get_snapshot(
        asOfDate: Optional[str] = query_pattern(default=None, pattern="^[0-9]{4}-[0-9]{2}-[0-9]{2}$"),
        vg_session: Optional[str] = Cookie(default=None),
    ) -> Dict[str, Any]:
        sec.require_session(vg_session, None, ["viewer", "coordinator", "administrator"], require_csrf=False)
        eff_date = require_local_date(asOfDate, "asOfDate") if asOfDate else state["decision_date"]
        db = connect(eff_date)
        try:
            st = bank_state(db, state["bank_id"])
            lots = [dict(r) for r in db.execute("SELECT * FROM v_lot_physical_balances WHERE seed_bank_id=? ORDER BY lot_id;", (state["bank_id"],)).fetchall()]
            proxies = {r["lot_id"]: dict(r) for r in db.execute("SELECT * FROM v_lot_viability_proxy;").fetchall()}
            for l in lots:
                l["viability_proxy"] = proxies.get(l["lot_id"])
            proposals = [dict(r) for r in db.execute("SELECT * FROM proposals WHERE seed_bank_id=? ORDER BY created_at_utc DESC;", (state["bank_id"],)).fetchall()]
            credited_by_loan = {
                r[0]: int(r[1])
                for r in db.execute("SELECT loan_id, COALESCE(SUM(applied_to_contract_grams), 0) FROM return_receipts WHERE seed_bank_id=? GROUP BY loan_id;", (state["bank_id"],)).fetchall()
            }
            loans = []
            for r in db.execute("SELECT * FROM loan_issues WHERE seed_bank_id=? ORDER BY created_at_utc DESC;", (state["bank_id"],)).fetchall():
                d = dict(r)
                cred = credited_by_loan.get(d["loan_id"], 0)
                d["credited_grams"] = cred
                d["outstanding_grams"] = 0 if d["loan_status"] in ("SETTLED", "WAIVED") else max(0, int(d["contractual_due_grams"]) - cred - int(d["waived_grams"]))
                loans.append(d)
            audit = [dict(r) for r in db.execute("SELECT * FROM audit_events WHERE seed_bank_id=? ORDER BY rowid DESC LIMIT 30;", (state["bank_id"],)).fetchall()]
            seasons = [dict(r) for r in db.execute("SELECT * FROM agricultural_seasons WHERE seed_bank_id=?;", (state["bank_id"],)).fetchall()]
            varieties = [dict(r) for r in db.execute("SELECT * FROM seed_varieties WHERE seed_bank_id=?;", (state["bank_id"],)).fetchall()]
            reserves = [dict(r) for r in db.execute("SELECT * FROM reserve_policies WHERE seed_bank_id=?;", (state["bank_id"],)).fetchall()]
            issued_by_req = {
                r[0]: int(r[1])
                for r in db.execute("SELECT request_id, COALESCE(SUM(issued_grams), 0) FROM loan_issues WHERE seed_bank_id=? GROUP BY request_id;", (state["bank_id"],)).fetchall()
            }
            requests_rows = []
            for r in db.execute("SELECT * FROM seed_requests WHERE seed_bank_id=? ORDER BY received_order;", (state["bank_id"],)).fetchall():
                d = dict(r)
                ful = issued_by_req.get(d["request_id"], 0)
                d["fulfilled_grams"] = ful
                d["remaining_grams"] = 0 if d["request_status"] in ("FULFILLED_FULL", "DENIED_SHORTAGE", "CANCELLED") else max(0, int(d["requested_grams"]) - ful)
                requests_rows.append(d)
            return {
                "asOfDateLocal": eff_date,
                "dbMode": db.execute("SELECT db_mode FROM db_metadata WHERE singleton_id=1;").fetchone()[0],
                "syntheticOnlyCandidate": True,
                "bank": st["bank"],
                "seasons": seasons,
                "varieties": varieties,
                "lots": lots,
                "reserves": reserves,
                "requests": requests_rows,
                "proposals": proposals,
                "loans": loans,
                "auditEvents": audit,
            }
        finally:
            db.close()

    @app.get("/v1/varieties")
    def list_varieties(vg_session: Optional[str] = Cookie(default=None)) -> Dict[str, Any]:
        sec.require_session(vg_session, None, ["viewer", "coordinator", "administrator"], require_csrf=False)
        db = connect()
        try:
            rows = [dict(r) for r in db.execute("SELECT * FROM seed_varieties WHERE seed_bank_id=? ORDER BY variety_id;", (state["bank_id"],)).fetchall()]
            return {"varieties": rows}
        finally:
            db.close()

    @app.post("/v1/varieties", status_code=201)
    def create_variety(
        payload: VarietyCreateRequest,
        vg_session: Optional[str] = Cookie(default=None),
        x_vg_csrf: Optional[str] = Header(default=None, alias="X-VG-CSRF"),
    ) -> Dict[str, Any]:
        sess = sec.require_session(vg_session, x_vg_csrf, ["coordinator", "administrator"])
        require_text(payload.varietyId, "varietyId", 64)
        require_text(payload.varietyCode, "varietyCode", 40)
        db = connect()
        try:
            with transaction(db, True):
                before = db.execute("SELECT global_revision FROM seed_banks WHERE seed_bank_id=?;", (state["bank_id"],)).fetchone()[0]
                db.execute(
                    "INSERT INTO seed_varieties VALUES (?,?,?,?,?,?,'[]',NULL,'TRADITIONAL_LANDRACE','COMMON',?,?,?,0,?);",
                    (
                        payload.varietyId, state["bank_id"], normalize_nfc(payload.varietyCode), payload.cropType,
                        normalize_nfc(payload.nameEn), normalize_nfc(payload.nameTa),
                        payload.packetGramsNum, payload.packetGramsDen, int(payload.enforceWholePackets), utc_now_iso(),
                    ),
                )
                # Without a germination rule a variety could be stored but never shared. New varieties start
                # with the bank's provisional rule (decision D06); the reserve stays an administrator choice.
                rule = db.execute(
                    "SELECT low_stock_cutoff_grams, min_germination_ratio, max_test_age_days, min_representative_sample_grams, allowed_season_types_json "
                    "FROM conservation_criteria WHERE seed_bank_id=? AND is_active=1 ORDER BY rowid LIMIT 1;",
                    (state["bank_id"],),
                ).fetchone()
                rule = tuple(rule) if rule else (10000, 0.75, 180, 1000, '["SAMBA","NAVARAI"]')
                db.execute(
                    "INSERT INTO conservation_criteria VALUES (?,?,?,1,?,?,?,?,?,0,1,?,1,?);",
                    (f"criteria-{secrets.token_hex(8)}", state["bank_id"], payload.varietyId, *rule, sess["actor_id"], utc_now_iso()),
                )
                db.execute("UPDATE seed_banks SET global_revision=global_revision+1 WHERE seed_bank_id=?;", (state["bank_id"],))
                append_audit(db, state["bank_id"], Actor(sess["actor_id"], sess["role"]), "VARIETY_CREATED", payload.varietyId, before, before + 1, {"code": payload.varietyCode, "provisionalMinGerminationRatio": rule[1], "provisionalMaxTestAgeDays": rule[2]}, entity_type="variety")
            return {"varietyId": payload.varietyId, "status": "CREATED", "provisionalMinGerminationRatio": rule[1], "provisionalMaxTestAgeDays": rule[2]}
        except sqlite3.IntegrityError as exc:
            raise integrity_err(exc)
        finally:
            db.close()

    @app.get("/v1/lots")
    def list_lots(
        asOfDate: Optional[str] = query_pattern(default=None, pattern="^[0-9]{4}-[0-9]{2}-[0-9]{2}$"),
        vg_session: Optional[str] = Cookie(default=None),
    ) -> Dict[str, Any]:
        sec.require_session(vg_session, None, ["viewer", "coordinator", "administrator"], require_csrf=False)
        if asOfDate:
            require_local_date(asOfDate, "asOfDate")
        db = connect(asOfDate)
        try:
            lots = [dict(r) for r in db.execute("SELECT * FROM v_lot_physical_balances WHERE seed_bank_id=? ORDER BY lot_id;", (state["bank_id"],)).fetchall()]
            return {"asOfDateLocal": asOfDate or state["decision_date"], "lots": lots}
        finally:
            db.close()

    @app.post("/v1/receipts", status_code=201)
    def create_receipt(
        payload: ReceiptCreateRequest,
        vg_session: Optional[str] = Cookie(default=None),
        x_vg_csrf: Optional[str] = Header(default=None, alias="X-VG-CSRF"),
    ) -> Dict[str, Any]:
        sess = sec.require_session(vg_session, x_vg_csrf, ["coordinator", "administrator"])
        require_text(payload.lotCode, "lotCode")
        # A future-dated entry can never be removed from the append-only ledger and would block every screen.
        require_local_date(payload.intakeDateLocal, "intakeDateLocal", state["decision_date"])
        if payload.expiryDateLocal:
            require_local_date(payload.expiryDateLocal, "expiryDateLocal")
        db = connect()
        lot_id = f"lot-{secrets.token_hex(8)}"
        mov_id = f"mov-{secrets.token_hex(8)}"
        now = utc_now_iso()
        try:
            with transaction(db, True):
                before = db.execute("SELECT global_revision FROM seed_banks WHERE seed_bank_id=?;", (state["bank_id"],)).fetchone()[0]
                db.execute(
                    "INSERT INTO seed_lots VALUES (?,?,?,?,?,?,'OPENING_COUNT','UNTESTED','HOLD_UNTESTED',?,0,?);",
                    (lot_id, state["bank_id"], payload.varietyId, normalize_nfc(payload.lotCode), payload.intakeDateLocal, payload.expiryDateLocal, payload.provenance, now),
                )
                db.execute(
                    "INSERT INTO stock_movements VALUES (?,?,?,?,'OPENING_BALANCE',?,?,1,NULL,?,?,'Receipt intake',?,?);",
                    (mov_id, state["bank_id"], lot_id, SEASON, payload.grams, mov_id, sess["actor_id"], payload.intakeDateLocal, payload.provenance, now),
                )
                db.execute("UPDATE seed_banks SET global_revision=global_revision+1 WHERE seed_bank_id=?;", (state["bank_id"],))
                append_audit(db, state["bank_id"], Actor(sess["actor_id"], sess["role"]), "RECEIPT_POSTED", lot_id, before, before + 1, {"grams": payload.grams}, entity_type="lot")
            return {"lotId": lot_id, "movementId": mov_id, "distributionEligibility": "HOLD_UNTESTED"}
        except sqlite3.IntegrityError as exc:
            raise integrity_err(exc)
        finally:
            db.close()

    @app.post("/v1/tests", status_code=201)
    def post_quality_test(
        payload: QualityTestCreateRequest,
        vg_session: Optional[str] = Cookie(default=None),
        x_vg_csrf: Optional[str] = Header(default=None, alias="X-VG-CSRF"),
    ) -> Dict[str, Any]:
        sess = sec.require_session(vg_session, x_vg_csrf, ["coordinator", "administrator"])
        db = connect()
        try:
            test_id = f"qt-{secrets.token_hex(8)}"
            return post_quality_test_atomic(
                db,
                test_id=test_id,
                seed_bank_id=state["bank_id"],
                lot_id=payload.lotId,
                season_id=getattr(payload, "seasonId", SEASON),
                test_date_local=payload.testDateLocal,
                test_method=payload.testMethod,
                tested_seed_count=payload.testedSeedCount,
                germinated_seed_count=payload.germinatedSeedCount,
                moisture_pct=getattr(payload, 'moisturePct', None),
                physical_purity_pct=getattr(payload, 'physicalPurityPct', None),
                pest_damage_observed=int(bool(getattr(payload, 'pestDamageObserved', False))),
                destructive_sample_grams=getattr(payload, 'destructiveSampleGrams', 0),
                recorded_by=sess['actor_id'],
                notes=getattr(payload, 'notes', None),
                actor_role=sess["role"],
                as_of_date=state["decision_date"],
            )
        except DomainIntegrityError as exc:
            raise err_resp(exc.status_code, exc.code, exc.message, details=exc.details)
        finally:
            db.close()

    @app.get("/v1/requests")
    def list_requests(vg_session: Optional[str] = Cookie(default=None)) -> Dict[str, Any]:
        sec.require_session(vg_session, None, ["viewer", "coordinator", "administrator"], require_csrf=False)
        db = connect()
        try:
            issued_by_req = {
                r[0]: int(r[1])
                for r in db.execute("SELECT request_id, COALESCE(SUM(issued_grams), 0) FROM loan_issues WHERE seed_bank_id=? GROUP BY request_id;", (state["bank_id"],)).fetchall()
            }
            rows = []
            for r in db.execute("SELECT * FROM seed_requests WHERE seed_bank_id=? ORDER BY received_order;", (state["bank_id"],)).fetchall():
                d = dict(r)
                ful = issued_by_req.get(d["request_id"], 0)
                d["fulfilled_grams"] = ful
                d["remaining_grams"] = 0 if d["request_status"] in ("FULFILLED_FULL", "DENIED_SHORTAGE", "CANCELLED") else max(0, int(d["requested_grams"]) - ful)
                rows.append(d)
            return {"requests": rows}
        finally:
            db.close()

    @app.post("/v1/requests", status_code=201)
    def create_request(
        payload: SeedRequestCreate,
        vg_session: Optional[str] = Cookie(default=None),
        x_vg_csrf: Optional[str] = Header(default=None, alias="X-VG-CSRF"),
    ) -> Dict[str, Any]:
        sess = sec.require_session(vg_session, x_vg_csrf, ["coordinator", "administrator"])
        require_local_date(payload.requestDateLocal, "requestDateLocal", state["decision_date"])
        db = connect()
        req_id = f"req-{secrets.token_hex(8)}"
        now = utc_now_iso()
        try:
            with transaction(db, True):
                before = db.execute("SELECT global_revision FROM seed_banks WHERE seed_bank_id=?;", (state["bank_id"],)).fetchone()[0]
                next_ord = db.execute("SELECT COALESCE(MAX(received_order), 0) + 1 FROM seed_requests WHERE seed_bank_id=? AND season_id=? AND variety_id=?;", (state["bank_id"], payload.seasonId, payload.varietyId)).fetchone()[0]
                db.execute(
                    "INSERT INTO seed_requests VALUES (?,?,?,?,?,?,?,?,?,'OPEN',?);",
                    (req_id, state["bank_id"], payload.seasonId, payload.varietyId, normalize_nfc(payload.anonymousGroupCode), next_ord, payload.requestedGrams, payload.approvedMinGrams, payload.requestDateLocal, now),
                )
                db.execute("UPDATE seed_banks SET global_revision=global_revision+1 WHERE seed_bank_id=?;", (state["bank_id"],))
                append_audit(db, state["bank_id"], Actor(sess["actor_id"], sess["role"]), "REQUEST_CREATED", req_id, before, before + 1, {"requestedGrams": payload.requestedGrams}, entity_type="request")
            return {"requestId": req_id, "receivedOrder": next_ord, "status": "OPEN"}
        except sqlite3.IntegrityError as exc:
            raise integrity_err(exc)
        finally:
            db.close()

    @app.get("/v1/reserves")
    def list_reserves(vg_session: Optional[str] = Cookie(default=None)) -> Dict[str, Any]:
        sec.require_session(vg_session, None, ["viewer", "coordinator", "administrator"], require_csrf=False)
        db = connect()
        try:
            rows = [dict(r) for r in db.execute("SELECT * FROM reserve_policies WHERE seed_bank_id=? ORDER BY policy_version DESC;", (state["bank_id"],)).fetchall()]
            return {"reserves": rows}
        finally:
            db.close()

    @app.post("/v1/reserves", status_code=201)
    def update_reserve_policy(
        payload: ReservePolicyCreate,
        vg_session: Optional[str] = Cookie(default=None),
        x_vg_csrf: Optional[str] = Header(default=None, alias="X-VG-CSRF"),
    ) -> Dict[str, Any]:
        sess = sec.require_session(vg_session, x_vg_csrf, ["administrator"])
        db = connect()
        pol_id = f"floor-{secrets.token_hex(8)}"
        now = utc_now_iso()
        try:
            with transaction(db, True):
                before = db.execute("SELECT global_revision FROM seed_banks WHERE seed_bank_id=?;", (state["bank_id"],)).fetchone()[0]
                next_ver = db.execute("SELECT COALESCE(MAX(policy_version), 0) + 1 FROM reserve_policies WHERE seed_bank_id=? AND variety_id=? AND season_id=?;", (state["bank_id"], payload.varietyId, payload.seasonId)).fetchone()[0]
                db.execute("UPDATE reserve_policies SET is_active=0 WHERE seed_bank_id=? AND variety_id=? AND season_id=? AND is_active=1;", (state["bank_id"], payload.varietyId, payload.seasonId))
                db.execute(
                    "INSERT INTO reserve_policies VALUES (?,?,?,?,?,'FIXED_GRAMS',?,NULL,?,?,1,?);",
                    (pol_id, state["bank_id"], payload.varietyId, payload.seasonId, next_ver, payload.reserveGrams, payload.rationale, sess["actor_id"], now),
                )
                db.execute("UPDATE seed_banks SET global_revision=global_revision+1 WHERE seed_bank_id=?;", (state["bank_id"],))
                append_audit(db, state["bank_id"], Actor(sess["actor_id"], sess["role"]), "RESERVE_POLICY_VERSIONED", pol_id, before, before + 1, {"reserveGrams": payload.reserveGrams, "version": next_ver}, entity_type="reserve_policy")
            return {"reservePolicyId": pol_id, "policyVersion": next_ver, "reserveGrams": payload.reserveGrams}
        except sqlite3.IntegrityError as exc:
            raise integrity_err(exc)
        finally:
            db.close()

    @app.post("/v1/adjustments", status_code=201)
    def post_adjustment(
        payload: AdjustmentCreateRequest,
        response: Response,
        vg_session: Optional[str] = Cookie(default=None),
        x_vg_csrf: Optional[str] = Header(default=None, alias="X-VG-CSRF"),
        idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    ) -> Dict[str, Any]:
        req_roles = ["administrator"] if payload.eventKind == "REVERSAL_CORRECTION" else ["coordinator", "administrator"]
        sess = sec.require_session(vg_session, x_vg_csrf, req_roles)
        if getattr(payload, "eventKind", "") in DISALLOWED_DIRECT_ADJUSTMENT_KINDS:
            raise err_resp(422, "DISALLOWED_DIRECT_ADJUSTMENT_KIND", f"Event kind {payload.eventKind} cannot be posted via /v1/adjustments; use its atomic domain workflow.")
        if not idempotency_key or len(idempotency_key) > 128 or any(not 33 <= ord(ch) <= 126 for ch in idempotency_key):
            raise err_resp(400, "INVALID_IDEMPOTENCY_KEY", "Idempotency-Key must contain 1-128 visible ASCII characters")
        op = "POST_ADJUSTMENT_V1"
        fingerprint = hashlib.sha256(
            json.dumps(
                {"bankId": state["bank_id"], "role": sess["role"], "payload": dump_model(payload)},
                sort_keys=True,
                ensure_ascii=False,
                separators=(",", ":"),
                allow_nan=False,
            ).encode("utf-8")
        ).hexdigest()
        db = connect()
        mov_id = f"mov-adj-{secrets.token_hex(8)}"
        now = utc_now_iso()
        try:
            with transaction(db, True):
                prior = db.execute(
                    "SELECT payload_sha256, response_body_json FROM idempotency_records WHERE client_id=? AND operation_name=? AND idempotency_key=?;",
                    (sess["actor_id"], op, idempotency_key),
                ).fetchone()
                if prior is not None:
                    if prior["payload_sha256"] != fingerprint:
                        raise err_resp(409, "IDEMPOTENCY_CONFLICT", "Idempotency key already bound to another adjustment")
                    response.status_code = 200
                    return json.loads(prior["response_body_json"])
                # WS5: Proposed domain-linked reversal restriction (OFF by default until Project Lead approval)
                if state["enforce_loss_only_reversals"] and payload.eventKind == "REVERSAL_CORRECTION":
                    target = db.execute(
                        "SELECT movement_id, seed_bank_id, lot_id, season_id, event_kind, delta_grams FROM stock_movements WHERE movement_id=? AND seed_bank_id=? AND lot_id=?;",
                        (payload.counterEntryMovementId, state["bank_id"], payload.lotId),
                    ).fetchone()
                    if target is None:
                        raise err_resp(422, "REVERSAL_TARGET_NOT_FOUND", "Target movement does not exist in this seed bank and lot.")
                    if target["event_kind"] != "PHYSICAL_LOSS" or int(target["delta_grams"]) >= 0:
                        raise err_resp(422, "REVERSAL_REQUIRES_DOMAIN_REVIEW", f"Generic adjustment cannot reverse movement type '{target['event_kind']}'; requires domain-linked workflow.")
                    if target["season_id"] is None or target["season_id"] != payload.seasonId:
                        raise err_resp(422, "REVERSAL_SCOPE_MISMATCH", f"Target movement season '{target['season_id']}' does not match requested season '{payload.seasonId}'.")
                    if payload.deltaGrams <= 0:
                        raise err_resp(422, "REVERSAL_SIGN_INVALID", "Reversal of negative PHYSICAL_LOSS must have strictly positive deltaGrams.")
                    existing_rev = db.execute(
                        "SELECT COALESCE(SUM(delta_grams), 0) FROM stock_movements WHERE counter_entry_movement_id=? AND event_kind='REVERSAL_CORRECTION';",
                        (target["movement_id"],),
                    ).fetchone()[0]
                    if int(existing_rev) + int(payload.deltaGrams) > abs(int(target["delta_grams"])):
                        raise err_resp(422, "REVERSAL_EXCEEDS_ORIGINAL_LOSS", "Cumulative reversal exceeds original PHYSICAL_LOSS magnitude.")
                before = db.execute("SELECT global_revision FROM seed_banks WHERE seed_bank_id=?;", (state["bank_id"],)).fetchone()[0]
                db.execute(
                    "INSERT INTO stock_movements VALUES (?,?,?,?,?,?,?,1,?,?,?,?,'SYNTHETIC_FIXTURE',?);",
                    (mov_id, state["bank_id"], payload.lotId, payload.seasonId, payload.eventKind, payload.deltaGrams, mov_id, payload.counterEntryMovementId, sess["actor_id"], state["decision_date"], payload.reasonText, now),
                )
                db.execute("UPDATE seed_banks SET global_revision=global_revision+1 WHERE seed_bank_id=?;", (state["bank_id"],))
                append_audit(db, state["bank_id"], Actor(sess["actor_id"], sess["role"]), payload.eventKind, payload.lotId, before, before + 1, {"deltaGrams": payload.deltaGrams}, entity_type="stock_movement")
                result = {"movementId": mov_id, "eventKind": payload.eventKind, "deltaGrams": payload.deltaGrams}
                db.execute(
                    "INSERT INTO idempotency_records VALUES (?,?,?,?,?,?,?);",
                    (sess["actor_id"], op, idempotency_key, fingerprint, 201, json.dumps(result, sort_keys=True, separators=(",", ":")), now),
                )
            return result
        except sqlite3.IntegrityError as exc:
            raise integrity_err(exc)
        finally:
            db.close()

    @app.get("/v1/loans")
    def list_loans(vg_session: Optional[str] = Cookie(default=None)) -> Dict[str, Any]:
        sec.require_session(vg_session, None, ["viewer", "coordinator", "administrator"], require_csrf=False)
        db = connect()
        try:
            credited_by_loan = {
                r[0]: int(r[1])
                for r in db.execute("SELECT loan_id, COALESCE(SUM(applied_to_contract_grams), 0) FROM return_receipts WHERE seed_bank_id=? GROUP BY loan_id;", (state["bank_id"],)).fetchall()
            }
            rows = []
            for r in db.execute("SELECT * FROM loan_issues WHERE seed_bank_id=? ORDER BY created_at_utc DESC;", (state["bank_id"],)).fetchall():
                d = dict(r)
                cred = credited_by_loan.get(d["loan_id"], 0)
                d["credited_grams"] = cred
                d["outstanding_grams"] = 0 if d["loan_status"] in ("SETTLED", "WAIVED") else max(0, int(d["contractual_due_grams"]) - cred - int(d["waived_grams"]))
                rows.append(d)
            return {"loans": rows}
        finally:
            db.close()

    @app.post("/v1/returns")
    def post_return_blocked(
        vg_session: Optional[str] = Cookie(default=None),
        x_vg_csrf: Optional[str] = Header(default=None, alias="X-VG-CSRF"),
    ) -> Dict[str, Any]:
        sec.require_session(vg_session, x_vg_csrf, ["coordinator", "administrator"])
        # Workstream 4 / B-RET: Fail closed until Project Lead approves C05 settlement policy
        raise err_resp(
            422,
            "UNAPPROVED_POLICY_C05",
            "Operational return settlement is disabled pending Project Lead approval of C05 (quality-accepted vs receipt-time settlement). Isolated synthetic candidate is verified in engine/bridge_v04/c05_candidate/.",
            locale_key="error.unapproved_policy_c05",
        )

    @app.get("/v1/audit")
    def list_audit(vg_session: Optional[str] = Cookie(default=None)) -> Dict[str, Any]:
        sec.require_session(vg_session, None, ["viewer", "coordinator", "administrator"], require_csrf=False)
        db = connect()
        try:
            rows = [dict(r) for r in db.execute("SELECT * FROM audit_events WHERE seed_bank_id=? ORDER BY rowid DESC LIMIT 50;", (state["bank_id"],)).fetchall()]
            return {"auditEvents": rows}
        finally:
            db.close()

    @app.get("/v1/analytics")
    def get_analytics(vg_session: Optional[str] = Cookie(default=None)) -> Dict[str, Any]:
        sec.require_session(vg_session, None, ["viewer", "coordinator", "administrator"], require_csrf=False)
        db = connect()
        try:
            lots = [dict(r) for r in db.execute("SELECT * FROM v_lot_physical_balances WHERE seed_bank_id=?;", (state["bank_id"],)).fetchall()]
            total_phys = sum(int(l["physical_mass_grams"]) for l in lots)
            total_elig = sum(int(l["eligible_unreserved_grams"]) for l in lots)
            total_held = total_phys - total_elig
            loans_cnt = db.execute("SELECT COUNT(*), COALESCE(SUM(issued_grams),0), COALESCE(SUM(contractual_due_grams),0) FROM loan_issues WHERE seed_bank_id=?;", (state["bank_id"],)).fetchone()
            return {
                "asOfDateLocal": state["decision_date"],
                "totalPhysicalGrams": total_phys,
                "totalEligibleUnreservedGrams": total_elig,
                "totalHeldOrReservedGrams": total_held,
                "openLoansCount": int(loans_cnt[0]),
                "totalIssuedGrams": int(loans_cnt[1]),
                "totalContractualDueGrams": int(loans_cnt[2]),
            }
        finally:
            db.close()

    # --- WORKSTREAM 3: REAL ASTRA M1-M4 ENGINE ENDPOINTS (via Bridge v0.4) ---
    @app.post("/v1/planning/allocation/draft", status_code=201)
    def create_allocation_draft(
        payload: AllocationDraftRequest,
        vg_session: Optional[str] = Cookie(default=None),
        x_vg_csrf: Optional[str] = Header(default=None, alias="X-VG-CSRF"),
    ) -> Dict[str, Any]:
        sess = sec.require_session(vg_session, x_vg_csrf, ["coordinator", "administrator"])
        db = connect()
        try:
            return draft_allocation(
                db,
                Actor(sess["actor_id"], sess["role"]),
                state["bank_id"],
                payload.seasonId,
                payload.varietyId,
                payload.dueSeasonId,
                objective=payload.objective,
                timeout=12,
            )
        except EngineTimeout as exc:
            raise err_resp(504, "ENGINE_TIMEOUT", str(exc))
        except ContractError as exc:
            raise contract_err("CONTRACT_OR_POLICY_REJECTED", exc)
        finally:
            db.close()

    @app.post("/v1/planning/allocation/{proposal_id}/approve")
    def approve_allocation_draft(
        proposal_id: str,
        payload: AllocationApproveRequest,
        vg_session: Optional[str] = Cookie(default=None),
        x_vg_csrf: Optional[str] = Header(default=None, alias="X-VG-CSRF"),
        idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    ) -> Dict[str, Any]:
        sess = sec.require_session(vg_session, x_vg_csrf, ["coordinator", "administrator"])
        if not idempotency_key:
            raise err_resp(400, "MISSING_IDEMPOTENCY_KEY", "Idempotency-Key header is required")
        db = connect()
        try:
            # Check prior committed idempotency record to report idempotentReplay accurately
            prior = db.execute(
                "SELECT response_body_json FROM idempotency_records WHERE client_id=? AND operation_name='APPLY_ALLOCATION_LAB' AND idempotency_key=?;",
                (sess["actor_id"], idempotency_key),
            ).fetchone()
            # Never expose fault_hook via HTTP (Workstream 7)
            res = apply_allocation(
                db,
                Actor(sess["actor_id"], sess["role"]),
                proposal_id,
                payload.expectedRevision,
                idempotency_key,
                payload.reason,
            )
            return {**res, "idempotentReplay": prior is not None}
        except StaleProposal as exc:
            raise err_resp(409, "STALE_PROPOSAL", str(exc))
        except ContractError as exc:
            msg = str(exc)
            if "permission" in msg.lower():
                raise err_resp(403, "FORBIDDEN_ROLE", msg)
            if "idempotency" in msg.lower():
                raise err_resp(409, "IDEMPOTENCY_CONFLICT", msg)
            if "non-actionable proposal" in msg.lower():
                p_row = db.execute(
                    "SELECT proposal_status, proposal_mode FROM proposals WHERE proposal_id=?;",
                    (proposal_id,),
                ).fetchone()
                if p_row is not None and p_row["proposal_status"] == "APPROVED_APPLIED" and p_row["proposal_mode"] == "ALLOCATION":
                    raise err_resp(409, "PROPOSAL_ALREADY_APPLIED", "Allocation proposal already applied")
            raise contract_err("APPROVAL_REJECTED", exc)
        finally:
            db.close()

    @app.get("/v1/planning/reserve/preview")
    def get_reserve_preview(
        seasonId: str = Query(default=SEASON),
        varietyId: str = Query(default=VAR),
        vg_session: Optional[str] = Cookie(default=None),
    ) -> Dict[str, Any]:
        sec.require_session(vg_session, None, ["viewer", "coordinator", "administrator"], require_csrf=False)
        db = connect()
        try:
            return reserve_preview(db, state["bank_id"], seasonId, varietyId, timeout=12)
        except EngineTimeout as exc:
            raise err_resp(504, "ENGINE_TIMEOUT", str(exc))
        except ContractError as exc:
            raise contract_err("RESERVE_PREVIEW_REJECTED", exc)
        finally:
            db.close()

    @app.post("/v1/planning/simulation/preview")
    def post_simulation_preview(
        payload: SimulationPreviewRequest,
        vg_session: Optional[str] = Cookie(default=None),
        x_vg_csrf: Optional[str] = Header(default=None, alias="X-VG-CSRF"),
    ) -> Dict[str, Any]:
        sec.require_session(vg_session, x_vg_csrf, ["viewer", "coordinator", "administrator"])
        db = connect()
        try:
            return simulation_preview(
                db,
                state["bank_id"],
                payload.seasonId,
                payload.varietyId,
                scenario=payload.scenario,
                opening_receipts_in_transit=payload.openingReceiptsInTransit,
                timeout=12,
            )
        except EngineTimeout as exc:
            raise err_resp(504, "ENGINE_TIMEOUT", str(exc))
        except ContractError as exc:
            raise contract_err("SIMULATION_REJECTED", exc)
        finally:
            db.close()

    @app.post("/v1/planning/conservation/preview")
    def post_conservation_preview(
        payload: ConservationPreviewRequest,
        vg_session: Optional[str] = Cookie(default=None),
        x_vg_csrf: Optional[str] = Header(default=None, alias="X-VG-CSRF"),
    ) -> Dict[str, Any]:
        sec.require_session(vg_session, x_vg_csrf, ["viewer", "coordinator", "administrator"])
        db = connect()
        try:
            return conservation_preview(
                db,
                state["bank_id"],
                payload.targetSeasonId,
                sources=payload.sources,
                net_plot_slots=payload.netPlotSlots,
                timeout=12,
            )
        except EngineTimeout as exc:
            raise err_resp(504, "ENGINE_TIMEOUT", str(exc))
        except ContractError as exc:
            raise contract_err("CONSERVATION_REJECTED", exc)
        finally:
            db.close()

    # --- Complete 8-Template (TPL-01..08) CSV/XLSX Import & Formula-Safe Export ---
    @app.post("/v1/imports/preview")
    def preview_import(
        payload: UnifiedImportPreviewRequest,
        vg_session: Optional[str] = Cookie(default=None),
        x_vg_csrf: Optional[str] = Header(default=None, alias="X-VG-CSRF"),
    ) -> Dict[str, Any]:
        sec.require_session(vg_session, x_vg_csrf, ["coordinator", "administrator"])
        db = connect_for_import()
        try:
            return preview_import_payload(
                db,
                seed_bank_id=state["bank_id"],
                csv_text=payload.csvText,
                xlsx_base64=payload.xlsxBase64,
                template_id=payload.templateId,
            )
        except ValueError as exc:
            raise err_resp(422, "IMPORT_VALIDATION_FAILED", str(exc))
        finally:
            db.close()

    @app.post("/v1/imports/commit", status_code=201)
    def commit_import(
        payload: UnifiedImportCommitRequest,
        vg_session: Optional[str] = Cookie(default=None),
        x_vg_csrf: Optional[str] = Header(default=None, alias="X-VG-CSRF"),
    ) -> Dict[str, Any]:
        sess = sec.require_session(vg_session, x_vg_csrf, ["coordinator", "administrator"])
        db = connect_for_import()
        try:
            prev = preview_import_payload(
                db,
                seed_bank_id=state["bank_id"],
                csv_text=payload.csvText,
                xlsx_base64=payload.xlsxBase64,
                template_id=payload.templateId,
            )
            if prev["previewDigest"] != payload.expectedPreviewDigest:
                raise err_resp(409, "STALE_OR_MODIFIED_IMPORT_PREVIEW", "Payload or workspace revision changed since preview")
            if not prev["valid"]:
                raise err_resp(422, "IMPORT_HAS_ERRORS", "All-or-nothing import rejected due to row errors", details=prev["errors"])
            if not prev["canCommit"]:
                raise err_resp(422, "IMPORT_TEMPLATE_POLICY_BLOCKED", f"Template {prev['templateId']} is preview/reconciliation-only or policy-blocked", details=prev["warnings"])

            now = utc_now_iso()
            tpl = prev["templateId"]
            rows = prev["normalizedRows"]
            db.execute("""
                CREATE TABLE IF NOT EXISTS import_source_events (
                    seed_bank_id TEXT NOT NULL,
                    template_id TEXT NOT NULL,
                    source_namespace TEXT NOT NULL,
                    source_event_id TEXT NOT NULL,
                    canonical_payload_sha256 TEXT NOT NULL,
                    created_at_utc TEXT NOT NULL,
                    PRIMARY KEY (seed_bank_id, template_id, source_namespace, source_event_id)
                );
            """)
            imported_count = 0
            replayed_count = 0
            with transaction(db, True):
                curr_rev = db.execute("SELECT global_revision FROM seed_banks WHERE seed_bank_id=?;", (state["bank_id"],)).fetchone()[0]
                if curr_rev != payload.expectedRevision:
                    raise err_resp(409, "STALE_IMPORT_PREVIEW", f"Revision changed: expected {payload.expectedRevision}, current {curr_rev}")
                for r in rows:
                    src_ev = r.get("sourceEventId")
                    src_ns = r.get("sourceNamespace") or "default"
                    if src_ev:
                        canon_obj = {k: v for k, v in r.items() if k not in ("rowNumber",)}
                        canon_hash = hashlib.sha256(
                            json.dumps(canon_obj, sort_keys=True, separators=(",", ":")).encode("utf-8")
                        ).hexdigest()
                        existing_ev = db.execute(
                            "SELECT canonical_payload_sha256 FROM import_source_events WHERE seed_bank_id=? AND template_id=? AND source_namespace=? AND source_event_id=?;",
                            (state["bank_id"], tpl, src_ns, src_ev),
                        ).fetchone()
                        if existing_ev:
                            if existing_ev[0] != canon_hash:
                                raise err_resp(
                                    409,
                                    "SOURCE_EVENT_PAYLOAD_CONFLICT",
                                    f"source_event_id '{src_ev}' already committed with different canonical payload",
                                )
                            replayed_count += 1
                            continue
                        db.execute(
                            "INSERT INTO import_source_events VALUES (?,?,?,?,?,?);",
                            (state["bank_id"], tpl, src_ns, src_ev, canon_hash, now),
                        )
                    imported_count += 1
                    if tpl in ("LEGACY_LOT_CSV", "TPL-01"):
                        lid = r.get("lotId") or f"lot-imp-{secrets.token_hex(8)}"
                        mov_id = f"mov-imp-{secrets.token_hex(8)}"
                        db.execute(
                            "INSERT INTO seed_lots VALUES (?,?,?,?,?,NULL,?,'UNTESTED',?,?,0,?);",
                            (
                                lid,
                                state["bank_id"],
                                r["varietyId"],
                                r["lotCode"],
                                r["receivedDate"],
                                r.get("sourceType", "EXTERNAL_RECEIPT"),
                                r.get("lotStatus", "HOLD_UNTESTED"),
                                r["provenance"],
                                now,
                            ),
                        )
                        db.execute(
                            "INSERT INTO stock_movements VALUES (?,?,?,?,'OPENING_BALANCE',?,?,1,NULL,?,?,'Batch import',?,?);",
                            (mov_id, state["bank_id"], lid, payload.seasonId, r["grams"], mov_id, sess["actor_id"], r["receivedDate"], r["provenance"], now),
                        )
                    elif tpl == "TPL-04":
                        insert_quality_test(
                            db,
                            test_id=f"qt-imp-{secrets.token_hex(8)}",
                            seed_bank_id=state["bank_id"],
                            lot_id=r["lotId"],
                            test_date_local=r["testDate"],
                            test_method=r["testMethod"],
                            tested_seed_count=r["sampleSize"],
                            germinated_seed_count=r["germinated"],
                            pest_damage_observed=r["pestDamage"],
                            recorded_by=sess["actor_id"],
                        )
                    elif tpl == "TPL-05":
                        max_ord = int(db.execute("SELECT coalesce(max(received_order), 0) FROM seed_requests WHERE seed_bank_id=?;", (state["bank_id"],)).fetchone()[0])
                        qid = f"req-imp-{r['requestRef']}-{secrets.token_hex(8)}"
                        db.execute(
                            "INSERT INTO seed_requests VALUES (?,?,?,?,?,?,?,0,?,'OPEN',?);",
                            (qid, state["bank_id"], r["seasonId"], r["varietyId"], r["farmerCode"], max_ord + 1, r["requestedGrams"], r["requestedDate"], now),
                        )
                    elif tpl == "TPL-06":
                        mov_id = f"mov-loss-{secrets.token_hex(8)}"
                        db.execute(
                            "INSERT INTO stock_movements VALUES (?,?,?,?,?,?,?,1,NULL,?,?,?,?,?);",
                            (mov_id, state["bank_id"], r["lotId"], payload.seasonId, "PHYSICAL_LOSS", -r["lossGrams"], mov_id, sess["actor_id"], r["adjustmentDate"], r["reasonText"], r["provenance"], now),
                        )
                if imported_count > 0:
                    db.execute("UPDATE seed_banks SET global_revision=global_revision+1 WHERE seed_bank_id=?;", (state["bank_id"],))
                    append_audit(
                        db,
                        state["bank_id"],
                        Actor(sess["actor_id"], sess["role"]),
                        "BATCH_IMPORT_COMMITTED",
                        payload.expectedPreviewDigest[:12],
                        curr_rev,
                        curr_rev + 1,
                        {"templateId": tpl, "importedRows": imported_count, "replayedRows": replayed_count},
                        entity_type="import",
                    )
            return {
                "status": "IMPORT_REPLAYED" if (imported_count == 0 and replayed_count > 0) else "IMPORT_COMMITTED",
                "templateId": tpl,
                "importedRows": imported_count,
                "replayedRows": replayed_count,
                "newRevision": curr_rev + (1 if imported_count > 0 else 0),
            }
        except ValueError as exc:
            raise err_resp(422, "IMPORT_VALIDATION_FAILED", str(exc))
        except sqlite3.IntegrityError as exc:
            raise integrity_err(exc)
        finally:
            db.close()

    @app.get("/v1/exports/inventory.csv")
    def export_csv(vg_session: Optional[str] = Cookie(default=None)) -> PlainTextResponse:
        sec.require_session(vg_session, None, ["viewer", "coordinator", "administrator"], require_csrf=False)
        db = connect()
        try:
            lots = [dict(r) for r in db.execute("SELECT * FROM v_lot_physical_balances WHERE seed_bank_id=? ORDER BY lot_id;", (state["bank_id"],)).fetchall()]
            return PlainTextResponse(content=export_inventory_csv(lots), media_type="text/csv")
        finally:
            db.close()

    # --- Recovery: Consistent Backup, Staged Verify & Guarded Atomic Restore ---
    @app.post("/v1/recovery/backup", status_code=201)
    def post_backup(
        vg_session: Optional[str] = Cookie(default=None),
        x_vg_csrf: Optional[str] = Header(default=None, alias="X-VG-CSRF"),
    ) -> Dict[str, Any]:
        sess = sec.require_session(vg_session, x_vg_csrf, ["administrator"])
        return create_verified_backup(state["db_path"], state["backup_dir"], sess["actor_id"])

    @app.post("/v1/recovery/verify")
    def post_restore_verify(
        payload: RestoreVerifyRequest,
        vg_session: Optional[str] = Cookie(default=None),
        x_vg_csrf: Optional[str] = Header(default=None, alias="X-VG-CSRF"),
    ) -> Dict[str, Any]:
        sec.require_session(vg_session, x_vg_csrf, ["administrator"])
        db = connect()
        try:
            live_mode = db.execute("SELECT db_mode FROM db_metadata WHERE singleton_id=1;").fetchone()[0]
        finally:
            db.close()
        try:
            return verify_backup_staged(Path(payload.backupPath), payload.expectedSha256, expected_db_mode=live_mode)
        except ValueError as exc:
            raise err_resp(400, "BACKUP_VERIFICATION_FAILED", str(exc))

    @app.post("/v1/recovery/restore")
    def post_restore_apply(
        payload: RestoreApplyRequest,
        vg_session: Optional[str] = Cookie(default=None),
        x_vg_csrf: Optional[str] = Header(default=None, alias="X-VG-CSRF"),
    ) -> Dict[str, Any]:
        sess = sec.require_session(vg_session, x_vg_csrf, ["administrator"])
        if not payload.confirmOverwriteLiveDb:
            raise err_resp(400, "RESTORE_CONFIRMATION_REQUIRED", "confirmOverwriteLiveDb=true is required")
        db = connect()
        try:
            live_mode = db.execute("SELECT db_mode FROM db_metadata WHERE singleton_id=1;").fetchone()[0]
        finally:
            db.close()
        try:
            res = apply_restore_guarded(
                state["db_path"],
                state["backup_dir"],
                Path(payload.backupPath),
                payload.expectedSha256,
                live_mode,
                sess["actor_id"],
            )
            state["restore_epoch"] = int(state.get("restore_epoch", 0)) + 1
            return res
        except ValueError as exc:
            raise err_resp(400, "RESTORE_REJECTED", str(exc))

    register_v06_routes(
        app,
        sec=sec,
        state=state,
        connect=connect,
        connect_for_import=connect_for_import,
        err_resp=err_resp,
    )
    register_seed_care_routes(app, sec=sec, state=state, connect=connect, err_resp=err_resp)

    active_frontend = FRONTEND_REACT_DIST if use_react_ui else FRONTEND_STATIC_FALLBACK
    if active_frontend.exists():
        app.mount("/static", StaticFiles(directory=str(active_frontend)), name="static")

        @app.get("/")
        def serve_index() -> FileResponse:
            return FileResponse(
                str(active_frontend / "index.html"),
                headers={"X-VG-UI-Mode": state["ui_mode"]},
            )

    return app


app = create_app()
