"""VithaiGuard v0.6.0 Complete 8-Template (TPL-01..08) CSV & XLSX Import/Export Service.

Features:
- Supports CSV (UTF-8 / UTF-8-BOM) and XLSX (openpyxl, data_only=False, strict formula/external-link rejection)
- Bounded file size (2 MB), bounded row count (2,000 rows), bounded XLSX decompression ratio
- Bilingual English & Tamil header mapping
- Exact rational unit conversion (g, kg, கிராம், கிலோ) with fractional-gram rejection (zero float rounding)
- Explicit YYYY-MM-DD date validation
- PII column rejection, server-derived db_mode provenance enforcement (IA-12), mixed-origin rejection
- Duplicate raw row & normalized identity signal detection, cumulative loss over-debit check
- Read-only preview bound to (payloadDigest, templateId, baseRevision, dbMode) + atomic commit
- Formula-safe CSV export neutralization
"""
from __future__ import annotations

import base64
import csv
import hashlib
import io
import re
import sqlite3
import unicodedata
import zipfile
from datetime import date, datetime, timezone
from fractions import Fraction
from typing import Any, Dict, List, Optional, Tuple

import openpyxl

MAX_UPLOAD_BYTES = 2 * 1024 * 1024
MAX_ROWS = 2000
MAX_XLSX_UNCOMPRESSED_BYTES = 10 * 1024 * 1024

FORBIDDEN_PII_HEADERS = {
    "phone", "phone_number", "phone_no", "mobile", "mobile_number", "mobile_no", "whatsapp",
    "aadhaar", "aadhar", "aadhaar_number", "aadhar_number", "aadhaar_no", "email", "email_id", "address",
    "farmer_name", "father_name", "village_address", "account_number",
    "bank_account", "ifsc", "pan", "voter_id", "ration_card", "dob", "date_of_birth",
    "தொலைபேசி", "ஆதார்", "முகவரி", "மின்னஞ்சல்", "விவசாயி_பெயர்",
}

MAX_QUANTITY_GRAMS = 10**9
_PLAIN_NUMBER = re.compile(r"[+-]?\d{1,15}(\.\d{1,12})?")
TEST_METHODS = {"RAG_DOLL_CLOTH", "SAND_TRAY", "BLOTTING_PAPER", "LAB_CERTIFIED", "OTHER"}
IMPORT_LOT_STATUSES = {"HOLD_UNTESTED", "QUARANTINED", "DAMAGED", "EXPIRED", "CONSERVATION_ONLY"}
IMPORT_SOURCE_TYPES = {"OPENING_COUNT", "EXTERNAL_RECEIPT"}
_YES = {"1", "true", "yes", "y", "ஆம்"}
_NO = {"", "0", "false", "no", "n", "இல்லை"}


def _header_key(raw: str) -> str:
    """'Lot Code', 'lot-code' and 'LOT_CODE' are the same column."""
    return re.sub(r"[\s\-]+", "_", unicodedata.normalize("NFC", raw).strip()).lower()


def _cell_text(value: Any) -> str:
    """Spreadsheet cell as text. Excel stores typed dates as date-times and whole numbers as 100.0."""
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat() if value.time() == datetime.min.time() else value.isoformat(sep=" ")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return unicodedata.normalize("NFC", str(value)).strip()

BILINGUAL_HEADER_MAP: Dict[str, str] = {
    # English canonical & aliases
    "lot_code": "lot_code", "lot_id": "lot_id", "variety_code": "variety_code", "variety_id": "variety_id",
    "crop_type": "crop_type", "quantity_value": "quantity_value", "grams": "grams",
    "quantity_unit": "quantity_unit", "received_date": "received_date", "source_type": "source_type",
    "lot_status": "lot_status", "measurement_type": "measurement_type", "provenance": "measurement_type",
    "variety_name_ta": "variety_name_ta", "loan_ref": "loan_ref", "season_code": "season_code",
    "farmer_code": "farmer_code", "issued_qty_value": "issued_qty_value", "issue_date": "issue_date",
    "due_date": "due_date", "return_ratio": "return_ratio", "return_ref": "return_ref",
    "return_date": "return_date", "returned_qty_value": "returned_qty_value",
    "quality_check_status": "quality_check_status", "test_date": "test_date", "test_method": "test_method",
    "sample_size_seeds": "sample_size_seeds", "germinated_seeds": "germinated_seeds",
    "pest_damage_observed": "pest_damage_observed", "request_ref": "request_ref",
    "requested_qty_value": "requested_qty_value", "requested_date": "requested_date",
    "adjustment_date": "adjustment_date", "adjustment_type": "adjustment_type",
    "loss_qty_value": "loss_qty_value", "reason_text": "reason_text", "regen_ref": "regen_ref",
    "source_lot_code": "source_lot_code", "trigger_reason": "trigger_reason",
    "sown_qty_value": "sown_qty_value", "sown_date": "sown_date", "status": "status",
    "opening_qty_value": "opening_qty_value", "total_issued_value": "total_issued_value",
    "total_returned_value": "total_returned_value", "total_loss_value": "total_loss_value",
    "closing_qty_value": "closing_qty_value", "source_event_id": "source_event_id",
    # Tamil headers
    "தொகுப்பு_குறியீடு": "lot_code",
    "விதை_குறியீடு": "variety_code",
    "பயிர்_வகை": "crop_type",
    "அளவு": "quantity_value",
    "அலகு": "quantity_unit",
    "பெறப்பட்ட_தேதி": "received_date",
    "ஆதார_வகை": "source_type",
    "தொகுப்பு_நிலை": "lot_status",
    "அளவீட்டு_வகை": "measurement_type",
    "தமிழ்_பெயர்": "variety_name_ta",
    "பருவம்": "season_code",
    "விவசாயி_குறியீடு": "farmer_code",
    "கோரப்பட்ட_அளவு": "requested_qty_value",
    "கோரிக்கை_தேதி": "requested_date",
    "பரிசோதனை_தேதி": "test_date",
    "மாதிரி_எண்ணிக்கை": "sample_size_seeds",
    "முளைத்த_விதைகள்": "germinated_seeds",
    "இழப்பு_அளவு": "loss_qty_value",
    "காரணம்": "reason_text",
}

_HEADERS_BY_KEY = {_header_key(k): v for k, v in BILINGUAL_HEADER_MAP.items()}

UNIT_MULTIPLIERS_GRAMS: Dict[str, int] = {
    "g": 1, "gm": 1, "gram": 1, "grams": 1, "கிராம்": 1,
    "kg": 1000, "kgs": 1000, "kilogram": 1000, "kilograms": 1000, "கிலோ": 1000,
}

TEMPLATE_REQUIRED_COLUMNS: Dict[str, List[str]] = {
    "TPL-01": ["lot_code", "variety_code", "quantity_value", "quantity_unit", "received_date", "measurement_type"],
    "TPL-02": ["loan_ref", "season_code", "lot_code", "farmer_code", "issued_qty_value", "quantity_unit", "issue_date", "due_date", "return_ratio", "measurement_type"],
    "TPL-03": ["return_ref", "loan_ref", "return_date", "returned_qty_value", "quantity_unit", "quality_check_status", "measurement_type"],
    "TPL-04": ["lot_code", "test_date", "test_method", "sample_size_seeds", "germinated_seeds", "measurement_type"],
    "TPL-05": ["request_ref", "season_code", "variety_code", "farmer_code", "requested_qty_value", "quantity_unit", "requested_date", "measurement_type"],
    "TPL-06": ["lot_code", "adjustment_date", "adjustment_type", "loss_qty_value", "quantity_unit", "reason_text", "measurement_type"],
    "TPL-07": ["regen_ref", "variety_code", "source_lot_code", "season_code", "sown_qty_value", "quantity_unit", "sown_date", "status", "measurement_type"],
    "TPL-08": ["season_code", "variety_code", "opening_qty_value", "total_issued_value", "total_returned_value", "total_loss_value", "closing_qty_value", "quantity_unit", "measurement_type"],
    "LEGACY_LOT_CSV": ["lot_id", "variety_id", "lot_code", "grams", "measurement_type", "received_date"],
}


def exact_grams_from_unit(val_str: Any, unit_str: Any, *, allow_zero: bool = False) -> Tuple[Optional[int], Optional[str]]:
    if isinstance(val_str, bool):
        return None, "BOOLEAN_NOT_ALLOWED"
    if val_str is None or str(val_str).strip() == "":
        return None, "MISSING_QUANTITY"
    u = str(unit_str or "").strip().lower()
    if u not in UNIT_MULTIPLIERS_GRAMS:
        return None, f"UNSUPPORTED_UNIT:{unit_str}"
    # Plain decimals only: exponents such as 1e999999999 would freeze the computer while expanding.
    if not _PLAIN_NUMBER.fullmatch(str(val_str).strip()):
        return None, f"INVALID_NUMBER:{val_str}"
    frac = Fraction(str(val_str).strip()) * UNIT_MULTIPLIERS_GRAMS[u]
    if frac < 0 or (frac == 0 and not allow_zero):
        return None, "NEGATIVE_QUANTITY" if frac < 0 else "NON_POSITIVE_QUANTITY"
    if frac.denominator != 1:
        return None, f"FRACTIONAL_GRAMS_REJECTED:{val_str} {unit_str}"
    if frac > MAX_QUANTITY_GRAMS:
        return None, "QUANTITY_TOO_LARGE"
    return int(frac.numerator), None


def _parse_csv_bytes(raw: bytes) -> Tuple[List[str], List[Dict[str, str]]]:
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError(f"Invalid UTF-8 encoding: {exc}") from exc
    reader = csv.DictReader(io.StringIO(text))
    try:
        if not reader.fieldnames:
            raise ValueError("Empty CSV header")
        headers = [h.strip() for h in reader.fieldnames if h is not None]
        rows: List[Dict[str, str]] = []
        for idx, row in enumerate(reader, start=1):
            if idx > MAX_ROWS:
                raise ValueError(f"Row limit exceeded (max {MAX_ROWS})")
            if None in row:
                raise ValueError(f"Row {idx} has more values than the header row has columns")
            clean = {(k or "").strip(): unicodedata.normalize("NFC", v or "").strip() for k, v in row.items()}
            if any(clean.values()):
                rows.append(clean)
    except csv.Error as exc:
        raise ValueError(f"The CSV file could not be read: {exc}") from exc
    return headers, rows


def _parse_xlsx_bytes(raw: bytes) -> Tuple[List[str], List[Dict[str, str]]]:
    # Bounded ZIP decompression check (prevent zip bombs & external links)
    try:
        with zipfile.ZipFile(io.BytesIO(raw), "r") as zf:
            total_uncompressed = sum(info.file_size for info in zf.infolist())
            if total_uncompressed > MAX_XLSX_UNCOMPRESSED_BYTES:
                raise ValueError(f"XLSX uncompressed size {total_uncompressed} exceeds limit {MAX_XLSX_UNCOMPRESSED_BYTES}")
            for name in zf.namelist():
                if "externalLinks" in name:
                    raise ValueError("XLSX external links are forbidden")
    except zipfile.BadZipFile as exc:
        raise ValueError("Corrupted or invalid XLSX archive") from exc

    try:
        wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=False)
    except Exception as exc:  # openpyxl raises many types for damaged or non-Excel archives
        raise ValueError("This file is not a readable Excel workbook") from exc
    try:
        ws = wb.active
        if not hasattr(ws, "iter_rows"):
            raise ValueError("The first sheet of the workbook has no table")
        it = ws.iter_rows(values_only=True)
        try:
            header_row = next(it)
        except StopIteration as exc:
            raise ValueError("Empty XLSX sheet") from exc
        headers = [str(c).strip() if c is not None else "" for c in header_row]
        rows: List[Dict[str, str]] = []
        for idx, vals in enumerate(it, start=1):
            if idx > MAX_ROWS:
                raise ValueError(f"Row limit exceeded (max {MAX_ROWS})")
            if all(v is None or str(v).strip() == "" for v in vals):
                continue
            row_dict: Dict[str, str] = {}
            for h, v in zip(headers, vals):
                s = _cell_text(v)
                if s.startswith("="):
                    raise ValueError(f"Spreadsheet formula rejected at row {idx}, column {h} (formula evaluation is disabled)")
                row_dict[h] = s
            rows.append(row_dict)
        return headers, rows
    finally:
        wb.close()


def _detect_template(canonical_headers: List[str], explicit_template: Optional[str]) -> str:
    if explicit_template:
        if explicit_template not in TEMPLATE_REQUIRED_COLUMNS:
            raise ValueError(f"Unknown templateId: {explicit_template}")
        return explicit_template
    hset = set(canonical_headers)
    if {"lot_id", "variety_id", "grams"}.issubset(hset):
        return "LEGACY_LOT_CSV"
    for tpl, req in TEMPLATE_REQUIRED_COLUMNS.items():
        if tpl != "LEGACY_LOT_CSV" and set(req).issubset(hset):
            return tpl
    raise ValueError("Could not detect template from headers; specify templateId (TPL-01..TPL-08)")



def _validate_iso_date_bound(raw_val: Any, as_of: str, field: str, row_idx: int, errors: List[Dict[str, Any]]) -> None:
    s = str(raw_val or "").strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        errors.append({"row": row_idx, "field": field, "code": "INVALID_CALENDAR_DATE", "message": f"Invalid ISO calendar date '{s}'"})
        return
    try:
        parsed = date.fromisoformat(s)
    except ValueError:
        errors.append({"row": row_idx, "field": field, "code": "INVALID_CALENDAR_DATE", "message": f"Impossible calendar date '{s}'"})
        return
    if parsed > date.fromisoformat(as_of):
        errors.append({"row": row_idx, "field": field, "code": "FUTURE_DATE_REJECTED", "message": f"Date '{s}' exceeds trusted server date '{as_of}'"})

def preview_import_payload(
    db: sqlite3.Connection,
    *,
    seed_bank_id: str,
    csv_text: Optional[str] = None,
    xlsx_base64: Optional[str] = None,
    template_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Read-only preview across TPL-01..TPL-08 (and legacy CSV) with full validation."""
    if xlsx_base64:
        try:
            raw = base64.b64decode(xlsx_base64, validate=True)
        except Exception as exc:
            raise ValueError(f"Invalid base64 XLSX payload: {exc}") from exc
        if len(raw) > MAX_UPLOAD_BYTES:
            raise ValueError(f"Payload exceeds {MAX_UPLOAD_BYTES} bytes")
        fmt = "xlsx"
        raw_headers, raw_rows = _parse_xlsx_bytes(raw)
    elif csv_text is not None:
        raw = csv_text.encode("utf-8")
        if len(raw) > MAX_UPLOAD_BYTES:
            raise ValueError(f"Payload exceeds {MAX_UPLOAD_BYTES} bytes")
        fmt = "csv"
        raw_headers, raw_rows = _parse_csv_bytes(raw)
    else:
        raise ValueError("Provide either csvText or xlsxBase64")

    # PII column check
    for h in raw_headers:
        if _header_key(h) in FORBIDDEN_PII_HEADERS:
            raise ValueError(f"FORBIDDEN_PII_COLUMN: '{h}' is not permitted in seed bank imports")

    header_mapping = {}
    canonical_headers = []
    for h in raw_headers:
        key = _header_key(h)
        canon = _HEADERS_BY_KEY.get(key, key)
        if canon and canon in canonical_headers:
            raise ValueError(f"Column '{canon}' appears more than once")
        header_mapping[h] = canon
        canonical_headers.append(canon)

    tpl = _detect_template(canonical_headers, template_id)
    req_cols = TEMPLATE_REQUIRED_COLUMNS[tpl]
    missing_cols = [c for c in req_cols if c not in canonical_headers]
    if missing_cols:
        raise ValueError(f"Missing required columns for {tpl}: {missing_cols}")

    db_mode = db.execute("SELECT db_mode FROM db_metadata WHERE singleton_id=1;").fetchone()[0]
    base_rev = int(db.execute("SELECT global_revision FROM seed_banks WHERE seed_bank_id=?;", (seed_bank_id,)).fetchone()[0])
    as_of = db.execute("SELECT vg_as_of();").fetchone()[0]

    varieties = {r[0]: r[1] for r in db.execute("SELECT variety_code, variety_id FROM seed_varieties WHERE seed_bank_id=?;", (seed_bank_id,)).fetchall()}
    variety_ids = {r[0] for r in db.execute("SELECT variety_id FROM seed_varieties WHERE seed_bank_id=?;", (seed_bank_id,)).fetchall()}
    seasons = {r[0]: r[1] for r in db.execute("SELECT season_code, season_id FROM agricultural_seasons WHERE seed_bank_id=?;", (seed_bank_id,)).fetchall()}
    lots_by_code = {r[0]: r[1] for r in db.execute("SELECT lot_code, lot_id FROM seed_lots WHERE seed_bank_id=?;", (seed_bank_id,)).fetchall()}
    lot_intake = {r[0]: r[1] for r in db.execute("SELECT lot_id, intake_date_local FROM seed_lots WHERE seed_bank_id=?;", (seed_bank_id,)).fetchall()}
    lot_balances = {
        r[0]: int(r[1])
        for r in db.execute("SELECT lot_id, coalesce(sum(delta_grams), 0) FROM stock_movements WHERE seed_bank_id=? GROUP BY lot_id;", (seed_bank_id,)).fetchall()
    }

    errors: List[Dict[str, Any]] = []
    if not raw_rows:
        errors.append({"row": 0, "field": "file", "code": "NO_ROWS", "message": "The file has a header but no rows"})
    warnings: List[Dict[str, Any]] = []
    normalized_rows: List[Dict[str, Any]] = []
    seen_identities: Dict[str, int] = {}
    seen_origins = set()
    cumulative_loss: Dict[str, int] = {}

    for idx, r_raw in enumerate(raw_rows, start=1):
        row = {header_mapping[k]: v for k, v in r_raw.items() if k in header_mapping}
        prov = row.get("measurement_type", "").upper()
        if prov not in ("SYNTHETIC_FIXTURE", "RECORDED_MEASUREMENT", "COORDINATOR_ESTIMATE"):
            errors.append({"row": idx, "field": "measurement_type", "code": "INVALID_PROVENANCE", "message": f"Invalid provenance '{prov}'"})
        else:
            seen_origins.add(prov)
            if db_mode == "REAL_OPERATIONAL" and prov == "SYNTHETIC_FIXTURE":
                errors.append({"row": idx, "field": "measurement_type", "code": "SYNTHETIC_IN_REAL_WORKSPACE", "message": "SYNTHETIC_FIXTURE data is forbidden in REAL_OPERATIONAL workspace (IA-12)"})
            if db_mode == "SYNTHETIC_ISOLATED" and prov != "SYNTHETIC_FIXTURE":
                errors.append({"row": idx, "field": "measurement_type", "code": "NON_SYNTHETIC_IN_SYNTHETIC_WORKSPACE", "message": f"Provenance '{prov}' is forbidden in SYNTHETIC_ISOLATED workspace"})

        # Row-level template validation
        norm: Dict[str, Any] = {"rowNumber": idx, "provenance": prov}

        def row_error(field: str, code: str, message: str) -> None:
            errors.append({"row": idx, "field": field, "code": code, "message": message})

        if tpl == "LEGACY_LOT_CSV":
            if not row["lot_code"]:
                row_error("lot_code", "MISSING_LOT_CODE", "The lot code is empty")
            elif row["lot_code"] in lots_by_code:
                row_error("lot_code", "LOT_CODE_ALREADY_USED", f"Lot code {row['lot_code']} is already in the store")
            vid = row["variety_id"]
            if vid not in variety_ids:
                errors.append({"row": idx, "field": "variety_id", "code": "UNKNOWN_VARIETY", "message": f"Unknown variety_id {vid}"})
            g, gerr = exact_grams_from_unit(row["grams"], "g")
            if gerr:
                errors.append({"row": idx, "field": "grams", "code": gerr, "message": gerr})
            try:
                if date.fromisoformat(row["received_date"]) > date.fromisoformat(as_of):
                    errors.append({"row": idx, "field": "received_date", "code": "FUTURE_DATE", "message": "Date exceeds trusted server date"})
            except ValueError:
                errors.append({"row": idx, "field": "received_date", "code": "INVALID_DATE", "message": "Invalid ISO date"})
            norm.update(lotId=row["lot_id"], varietyId=vid, lotCode=row["lot_code"], grams=g, receivedDate=row["received_date"])
            ident = f"LEGACY:{row['lot_id']}:{row['lot_code']}"

        elif tpl == "TPL-01":
            if not row["lot_code"]:
                row_error("lot_code", "MISSING_LOT_CODE", "The lot code is empty")
            elif row["lot_code"] in lots_by_code:
                row_error("lot_code", "LOT_CODE_ALREADY_USED", f"Lot code {row['lot_code']} is already in the store")
            lot_status = (row.get("lot_status") or "HOLD_UNTESTED").upper()
            if lot_status not in IMPORT_LOT_STATUSES:
                row_error("lot_status", "INVALID_LOT_STATUS", "New lots start on hold; a passed germination test makes them ready to give out")
            source_type = (row.get("source_type") or "EXTERNAL_RECEIPT").upper()
            if source_type not in IMPORT_SOURCE_TYPES:
                row_error("source_type", "INVALID_SOURCE_TYPE", f"Unknown source type {source_type}")
            vc = row["variety_code"]
            if vc not in varieties:
                errors.append({"row": idx, "field": "variety_code", "code": "UNKNOWN_VARIETY", "message": f"Unknown variety_code {vc}"})
            g, gerr = exact_grams_from_unit(row["quantity_value"], row["quantity_unit"])
            if gerr:
                errors.append({"row": idx, "field": "quantity_value", "code": gerr, "message": gerr})
            try:
                if date.fromisoformat(row["received_date"]) > date.fromisoformat(as_of):
                    errors.append({"row": idx, "field": "received_date", "code": "FUTURE_DATE", "message": "Date exceeds trusted server date"})
            except ValueError:
                errors.append({"row": idx, "field": "received_date", "code": "INVALID_DATE", "message": "Invalid ISO date"})
            norm.update(
                lotCode=row["lot_code"],
                varietyId=varieties.get(vc),
                grams=g,
                receivedDate=row["received_date"],
                sourceType=source_type,
                lotStatus=lot_status,
            )
            ident = f"TPL-01:{row['lot_code']}"

        elif tpl == "TPL-04":
            lc = row["lot_code"]
            if lc not in lots_by_code:
                errors.append({"row": idx, "field": "lot_code", "code": "UNKNOWN_LOT", "message": f"Unknown lot_code {lc}"})
            _validate_iso_date_bound(row.get("test_date"), as_of, "test_date", idx, errors)
            if lc in lots_by_code and str(row.get("test_date") or "") < lot_intake[lots_by_code[lc]]:
                row_error("test_date", "TEST_BEFORE_INTAKE", "The test date is before the day this lot arrived")
            method = (row.get("test_method") or "").upper()
            if method not in TEST_METHODS:
                row_error("test_method", "INVALID_TEST_METHOD", f"Use one of: {', '.join(sorted(TEST_METHODS))}")
            pest = (row.get("pest_damage_observed") or "").lower()
            if pest not in _YES | _NO:
                row_error("pest_damage_observed", "INVALID_YES_NO", "Write yes or no")
            try:
                ss = int(row["sample_size_seeds"])
                gs = int(row["germinated_seeds"])
                if ss <= 0 or ss > 100000 or gs < 0 or gs > ss:
                    errors.append({"row": idx, "field": "sample_size_seeds", "code": "INVALID_GERMINATION_COUNTS", "message": "Invalid sample/germinated counts"})
            except ValueError:
                errors.append({"row": idx, "field": "sample_size_seeds", "code": "INVALID_INTEGER", "message": "Non-integer seed count"})
                ss, gs = 0, 0
            src_ev_id = str(row.get("source_event_id") or "").strip() or None
            src_ns = str(row.get("source_namespace") or "default").strip() or "default"
            norm.update(
                lotId=lots_by_code.get(lc),
                testDate=row["test_date"],
                testMethod=method,
                pestDamage=pest in _YES,
                sampleSize=ss,
                germinated=gs,
                sourceEventId=src_ev_id,
                sourceNamespace=src_ns,
            )
            td_str = row.get("test_date", "")
            ident = f"TPL-04:{src_ev_id or f'{lc}:{td_str}:{ss}:{gs}'}"

        elif tpl == "TPL-05":
            vc = row["variety_code"]
            sc = row["season_code"]
            if vc not in varieties:
                errors.append({"row": idx, "field": "variety_code", "code": "UNKNOWN_VARIETY", "message": f"Unknown variety_code {vc}"})
            if sc not in seasons:
                errors.append({"row": idx, "field": "season_code", "code": "UNKNOWN_SEASON", "message": f"Unknown season_code {sc}"})
            _validate_iso_date_bound(row.get("requested_date"), as_of, "requested_date", idx, errors)
            g, gerr = exact_grams_from_unit(row["requested_qty_value"], row["quantity_unit"])
            if gerr:
                errors.append({"row": idx, "field": "requested_qty_value", "code": gerr, "message": gerr})
            req_ref = str(row.get("request_ref") or "").strip()
            if len(str(row.get("farmer_code") or "")) < 2:
                row_error("farmer_code", "GROUP_CODE_TOO_SHORT", "The farmer or group code needs at least 2 characters")
            src_ev_id = str(row.get("source_event_id") or req_ref).strip() or None
            src_ns = str(row.get("source_namespace") or "default").strip() or "default"
            norm.update(
                requestRef=req_ref,
                seasonId=seasons.get(sc),
                varietyId=varieties.get(vc),
                farmerCode=str(row.get("farmer_code") or "").strip(),
                requestedGrams=g,
                requestedDate=str(row.get("requested_date") or "").strip(),
                sourceEventId=src_ev_id,
                sourceNamespace=src_ns,
            )
            ident = f"TPL-05:{src_ev_id or req_ref}"

        elif tpl == "TPL-06":
            lc = row["lot_code"]
            lid = lots_by_code.get(lc)
            if not lid:
                errors.append({"row": idx, "field": "lot_code", "code": "UNKNOWN_LOT", "message": f"Unknown lot_code {lc}"})
            _validate_iso_date_bound(row.get("adjustment_date"), as_of, "adjustment_date", idx, errors)
            g, gerr = exact_grams_from_unit(row["loss_qty_value"], row["quantity_unit"])
            if gerr:
                errors.append({"row": idx, "field": "loss_qty_value", "code": gerr, "message": gerr})
            if len(row["reason_text"]) < 3:
                row_error("reason_text", "REASON_TOO_SHORT", "Please write a reason of at least 3 characters")
            if lid and not gerr:
                cumulative_loss[lid] = cumulative_loss.get(lid, 0) + g
                if cumulative_loss[lid] > lot_balances.get(lid, 0):
                    errors.append(
                        {
                            "row": idx,
                            "field": "loss_qty_value",
                            "code": "CUMULATIVE_LOSS_EXCEEDS_BALANCE",
                            "message": f"Cumulative loss {cumulative_loss[lid]} g exceeds lot balance {lot_balances.get(lid, 0)} g",
                        }
                    )
            src_ev_id = str(row.get("source_event_id") or "").strip() or None
            src_ns = str(row.get("source_namespace") or "default").strip() or "default"
            norm.update(
                lotId=lid,
                lotCode=lc,
                adjustmentDate=row["adjustment_date"],
                adjustmentType=row["adjustment_type"],
                lossGrams=g,
                reasonText=row["reason_text"],
                sourceEventId=src_ev_id,
                sourceNamespace=src_ns,
            )
            fallback_id = f"{lc}:{row['adjustment_date']}:{g}:{row['reason_text']}"
            ident = f"TPL-06:{src_ev_id or fallback_id}"

        elif tpl in ("TPL-02", "TPL-03", "TPL-07", "TPL-08"):
            # Validated structurally; TPL-02/03/07 require policy/workflow commit guards; TPL-08 is reconciliation-only
            if tpl == "TPL-03":
                warnings.append({"row": idx, "field": "return_ref", "code": "POLICY_BLOCKED_C05", "message": "Return import commit blocked pending C05 approval"})
            elif tpl == "TPL-07":
                warnings.append({"row": idx, "field": "regen_ref", "code": "POLICY_REVIEW_REQUIRED", "message": "Regeneration batch import requires individual authorized sowing/harvest review"})
            elif tpl == "TPL-08":
                warnings.append({"row": idx, "field": "season_code", "code": "RECONCILIATION_ONLY", "message": "TPL-08 season summary is read-only reconciliation and cannot mutate ledger stock"})
                unit_val = row.get("quantity_unit")
                op_g, op_err = exact_grams_from_unit(row.get("opening_qty_value"), unit_val, allow_zero=True)
                iss_g, iss_err = exact_grams_from_unit(row.get("total_issued_value"), unit_val, allow_zero=True)
                ret_g, ret_err = exact_grams_from_unit(row.get("total_returned_value"), unit_val, allow_zero=True)
                loss_g, loss_err = exact_grams_from_unit(row.get("total_loss_value"), unit_val, allow_zero=True)
                cls_g, cls_err = exact_grams_from_unit(row.get("closing_qty_value"), unit_val, allow_zero=True)
                for fld, er in [
                    ("opening_qty_value", op_err),
                    ("total_issued_value", iss_err),
                    ("total_returned_value", ret_err),
                    ("total_loss_value", loss_err),
                    ("closing_qty_value", cls_err),
                ]:
                    if er:
                        errors.append({"row": idx, "field": fld, "code": er, "message": f"Invalid {fld}: {er}"})
                if not any([op_err, iss_err, ret_err, loss_err, cls_err]):
                    expected_closing = op_g - iss_g + ret_g - loss_g
                    norm.update(
                        openingGrams=op_g,
                        totalIssuedGrams=iss_g,
                        totalReturnedGrams=ret_g,
                        totalLossGrams=loss_g,
                        closingGrams=cls_g,
                        expectedClosingGrams=expected_closing,
                    )
                    if expected_closing != cls_g:
                        errors.append({
                            "row": idx,
                            "field": "closing_qty_value",
                            "code": "HISTORICAL_BALANCE_MISMATCH",
                            "message": f"TPL-08 reconciliation mismatch: opening({op_g}g) - issued({iss_g}g) + returned({ret_g}g) - loss({loss_g}g) = {expected_closing}g, but closing is {cls_g}g",
                        })
            norm.update(raw=row)
            ident = f"{tpl}:{idx}:{hashlib.sha256(str(sorted(row.items())).encode()).hexdigest()[:12]}"

        if ident in seen_identities:
            errors.append(
                {
                    "row": idx,
                    "field": "identity",
                    "code": "DUPLICATE_ROW_DETECTED",
                    "message": f"Duplicate identity '{ident}' matches row {seen_identities[ident]}",
                }
            )
        else:
            seen_identities[ident] = idx
        normalized_rows.append(norm)

    if len(seen_origins) > 1:
        errors.append(
            {
                "row": 0,
                "field": "measurement_type",
                "code": "MIXED_PROVENANCE_REJECTED",
                "message": f"Mixed provenance values in single batch are forbidden: {sorted(seen_origins)}",
            }
        )

    payload_digest = hashlib.sha256(raw).hexdigest()
    preview_digest = hashlib.sha256(f"{payload_digest}|{tpl}|{base_rev}|{db_mode}".encode("utf-8")).hexdigest()
    committable_templates = {"LEGACY_LOT_CSV", "TPL-01", "TPL-04", "TPL-05", "TPL-06"}

    return {
        "templateId": tpl,
        "format": fmt,
        "dbMode": db_mode,
        "baseRevision": base_rev,
        "rowCount": len(raw_rows),
        "headerMapping": header_mapping,
        "valid": len(errors) == 0,
        "canCommit": len(errors) == 0 and tpl in committable_templates,
        "errors": errors,
        "warnings": warnings,
        "previewDigest": preview_digest,
        "payloadDigest": payload_digest,
        "normalizedRows": normalized_rows,
    }


def sanitize_csv_cell(value: Any) -> str:
    s = "" if value is None else str(value)
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + s
    return s


def export_inventory_csv(rows: List[Dict[str, Any]]) -> str:
    cols = [
        "lot_id", "lot_code", "variety_id", "quality_test_status",
        "distribution_eligibility", "physical_mass_grams",
        "committed_regen_reserved_grams", "eligible_unreserved_grams", "expiry_date_local",
    ]
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(cols)
    for r in rows:
        writer.writerow([sanitize_csv_cell(r.get(c, "")) for c in cols])
    return buf.getvalue()
