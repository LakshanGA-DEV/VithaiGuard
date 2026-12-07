"""VithaiGuard v0.6.0 Versioned Database Migration Engine.

Supports explicit, transactional, rollback-safe migration from Neon 0.2.1-provisional
to 0.2.2-candidate-oa-g01 (permitting post-sowing FAILED regeneration while preserving
physical withdrawal_movement_id, all 128 triggers, 2 views, and logical balances).
Never auto-applied without explicit administrator action / Project Lead policy approval.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple


SOURCE_VERSION = "0.2.1-provisional"
TARGET_VERSION = "0.2.2-candidate-oa-g01"

OLD_CHECK = "OR (reservation_status IN ('PROPOSED', 'COMMITTED', 'CANCELLED', 'FAILED') AND withdrawal_movement_id IS NULL)"
NEW_CHECK = (
    "OR (reservation_status IN ('PROPOSED', 'COMMITTED', 'CANCELLED') AND withdrawal_movement_id IS NULL)\n"
    "        OR reservation_status = 'FAILED'"
)


def _q(ident: str) -> str:
    return '"' + ident.replace('"', '""') + '"'


def schema_objects(db: sqlite3.Connection) -> List[Tuple[str, str, str, Optional[str]]]:
    return [
        tuple(r)
        for r in db.execute(
            "SELECT type, name, tbl_name, sql FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%' ORDER BY type, name;"
        ).fetchall()
    ]


def schema_fingerprint(db: sqlite3.Connection) -> str:
    return hashlib.sha256(
        json.dumps(schema_objects(db), separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ).hexdigest()


def logical_snapshot_digest(db: sqlite3.Connection) -> Dict[str, Any]:
    """Independent logical data digest across operational tables for pre/post migration comparison."""
    tables = [
        "seed_banks",
        "seed_varieties",
        "agricultural_seasons",
        "seed_lots",
        "quality_tests",
        "stock_movements",
        "seed_requests",
        "loan_issues",
        "return_receipts",
        "regeneration_reservations",
        "audit_events",
    ]
    counts = {}
    hashes = {}
    for t in tables:
        cur = db.execute(f"SELECT * FROM {t} ORDER BY rowid;")
        rows = [list(r) for r in cur.fetchall()]
        counts[t] = len(rows)
        hashes[t] = hashlib.sha256(json.dumps(rows, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()
    return {"counts": counts, "tableHashes": hashes}


def run_candidate_migration_oa_g01(
    db_path: Path,
    *,
    backup_dir: Path,
    as_of_date: str = "2026-12-03",
    fault_hook: Optional[Callable[[str], None]] = None,
) -> Dict[str, Any]:
    """Executes transactional migration 0.2.1-provisional -> 0.2.2-candidate-oa-g01 with
    pre-migration safety backup, integrity/FK validation, and full rollback on interruption.
    """
    backup_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    pre_backup = backup_dir / f"pre_migration_{ts}.sqlite3"
    shutil.copy2(db_path, pre_backup)

    db = sqlite3.connect(str(db_path), isolation_level=None)
    db.create_function("vg_as_of", 0, lambda: as_of_date)
    db.execute("PRAGMA foreign_keys = ON;")
    db.execute("PRAGMA recursive_triggers = ON;")

    try:
        meta = db.execute("SELECT schema_version, db_mode FROM db_metadata WHERE singleton_id=1;").fetchone()
        if not meta:
            raise ValueError("Missing db_metadata row")
        if meta[0] != SOURCE_VERSION:
            raise ValueError(f"Unsupported source schema version: {meta[0]} (expected {SOURCE_VERSION})")

        pre_logical = logical_snapshot_digest(db)
        pre_fp = schema_fingerprint(db)

        db.execute("BEGIN IMMEDIATE;")
        try:
            if db.execute("PRAGMA foreign_key_check;").fetchall():
                raise ValueError("Source DB failed foreign_key_check")
            if [tuple(r) for r in db.execute("PRAGMA integrity_check;").fetchall()] != [("ok",)]:
                raise ValueError("Source DB failed integrity_check")

            objs = schema_objects(db)
            base_sql = next(r[3] for r in objs if r[0] == "table" and r[1] == "regeneration_reservations")
            if not base_sql or base_sql.count(OLD_CHECK) != 1:
                raise ValueError("Unexpected regeneration_reservations CHECK clause")

            triggers = [r for r in objs if r[0] == "trigger"]
            views = [r for r in objs if r[0] == "view"]
            indexes = [r for r in objs if r[0] == "index" and r[2] == "regeneration_reservations" and r[3] is not None]

            for _, name, _, _ in triggers:
                db.execute("DROP TRIGGER " + _q(name))
            for _, name, _, _ in reversed(views):
                db.execute("DROP VIEW " + _q(name))
            if fault_hook:
                fault_hook("after_drop_guards")

            rebuilt = base_sql.replace(OLD_CHECK, NEW_CHECK).replace(
                "CREATE TABLE regeneration_reservations", "CREATE TABLE _mig_regeneration_rebuild", 1
            )
            db.execute(rebuilt)
            db.execute("INSERT INTO _mig_regeneration_rebuild SELECT * FROM regeneration_reservations;")
            if fault_hook:
                fault_hook("after_copy")

            db.execute("DROP TABLE regeneration_reservations;")
            db.execute("ALTER TABLE _mig_regeneration_rebuild RENAME TO regeneration_reservations;")
            if fault_hook:
                fault_hook("after_replace")

            for _, _, _, sql in indexes:
                db.execute(sql)
            for _, _, _, sql in views:
                db.execute(sql)

            db.execute("UPDATE db_metadata SET schema_version=? WHERE singleton_id=1;", (TARGET_VERSION,))
            checksum = hashlib.sha256((OLD_CHECK + "\n" + NEW_CHECK).encode("utf-8")).hexdigest()
            db.execute(
                "INSERT INTO schema_migrations VALUES (?,?,?,?);",
                (
                    TARGET_VERSION,
                    datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    checksum,
                    "Candidate migration OA-G01: permit post-sowing FAILED state preserving withdrawal_movement_id",
                ),
            )
            for _, _, _, sql in triggers:
                db.execute(sql)
            if fault_hook:
                fault_hook("after_restore_guards")

            if db.execute("PRAGMA foreign_key_check;").fetchall():
                raise ValueError("Post-migration foreign_key_check failed")
            if [tuple(r) for r in db.execute("PRAGMA integrity_check;").fetchall()] != [("ok",)]:
                raise ValueError("Post-migration integrity_check failed")

            db.commit()
        except BaseException:
            db.rollback()
            raise

        post_logical = logical_snapshot_digest(db)
        assert pre_logical == post_logical, "Logical data mismatch after migration!"
        return {
            "status": "MIGRATED",
            "fromVersion": SOURCE_VERSION,
            "toVersion": TARGET_VERSION,
            "preSchemaFingerprint": pre_fp,
            "postSchemaFingerprint": schema_fingerprint(db),
            "logicalDataPreserved": True,
            "preBackupPath": str(pre_backup),
            "triggerCount": len(triggers),
            "viewCount": len(views),
        }
    finally:
        db.close()
