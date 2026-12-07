"""VithaiGuard v0.6.0 Consistent SQLite Backup, Staged Verification & Guarded Atomic Restore."""
from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from domain_integrity import SUPPORTED_SCHEMA_VERSIONS, verify_audit_chain

MAX_BACKUP_BYTES = 256 * 1024 * 1024


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _typed_cell(val: Any) -> Any:
    if val is None:
        return ["null", None]
    if isinstance(val, bool):
        return ["bool", val]
    if isinstance(val, int):
        return ["int", val]
    if isinstance(val, float):
        return ["float", repr(val)]
    if isinstance(val, bytes):
        return ["blob", val.hex()]
    return ["text", str(val)]


_SAFE_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")


def _safe_identifier(name: str) -> str:
    """Table names come from an uploaded backup's sqlite_master, so treat them as untrusted."""
    if not isinstance(name, str) or not _SAFE_IDENTIFIER.match(name):
        raise ValueError("Backup contains a table name that is not a plain SQL identifier")
    return name


def compute_logical_state(db_path: Path) -> Dict[str, Any]:
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        meta = conn.execute("SELECT schema_version, db_mode FROM db_metadata WHERE singleton_id=1;").fetchone()
        if not meta:
            raise ValueError("Missing db_metadata row")
        phys = int(conn.execute("SELECT coalesce(sum(delta_grams), 0) FROM stock_movements;").fetchone()[0])
        loans_cnt = int(conn.execute("SELECT count(*) FROM loan_issues;").fetchone()[0])
        tests_cnt = int(conn.execute("SELECT count(*) FROM quality_tests;").fetchone()[0])
        audit_res = verify_audit_chain(conn)
        rev = int(conn.execute("SELECT coalesce(max(global_revision), 0) FROM seed_banks;").fetchone()[0])

        # Full deterministic typed-row and schema fingerprint (P09)
        schema_objs = conn.execute(
            "SELECT type, name, tbl_name, coalesce(sql, '') FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY type, name;"
        ).fetchall()
        schema_hash = hashlib.sha256(
            json.dumps([list(r) for r in schema_objs], separators=(",", ":")).encode("utf-8")
        ).hexdigest()

        tables = [
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name;"
            ).fetchall()
        ]
        h_rows = hashlib.sha256()
        h_rows.update(f"SCHEMA:{schema_hash}\n".encode("utf-8"))
        table_row_counts: Dict[str, int] = {}
        for tbl in tables:
            tbl = _safe_identifier(tbl)
            cols = [r[1] for r in conn.execute(f'PRAGMA table_info("{tbl}");').fetchall()]
            rows = conn.execute(f'SELECT * FROM "{tbl}";').fetchall()
            table_row_counts[tbl] = len(rows)
            h_rows.update(f"TABLE:{tbl}:{','.join(cols)}\n".encode("utf-8"))
            encoded_rows = sorted(
                json.dumps([_typed_cell(c) for c in row], separators=(",", ":"), ensure_ascii=False)
                for row in rows
            )
            for er in encoded_rows:
                h_rows.update(er.encode("utf-8") + b"\n")

        full_logical_hash = h_rows.hexdigest()
        summary = {
            "schemaVersion": meta[0],
            "dbMode": meta[1],
            "globalRevision": rev,
            "totalPhysicalGrams": phys,
            "loanCount": loans_cnt,
            "qualityTestCount": tests_cnt,
            "auditEventCount": audit_res["eventCount"],
            "auditChainValid": audit_res["valid"],
            "schemaObjectHash": schema_hash,
            "tableRowCounts": table_row_counts,
            "logicalStateHash": full_logical_hash,
            "fingerprintScope": "FULL_TYPED_ROWS_AND_SCHEMA_OBJECTS",
            "authenticityNote": "Verifies internal checksum and full typed-row/schema logical consistency against an expected digest; does not provide cryptographic signature authenticity.",
        }
        return summary
    finally:
        conn.close()


def create_verified_backup(db_path: Path, backup_dir: Path, actor_id: str) -> Dict[str, Any]:
    backup_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    dest: Optional[Path] = None
    backup_id = ""
    for _ in range(64):
        nonce = secrets.token_hex(6)
        candidate = backup_dir / f"vithaiguard_backup_{ts}_{nonce}.sqlite3"
        try:
            fd = os.open(str(candidate), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(fd)
            dest = candidate
            backup_id = f"{ts}_{nonce}"
            break
        except FileExistsError:
            continue
    if dest is None:
        raise RuntimeError("REC-03: Failed to allocate collision-free backup filename")

    src_conn = sqlite3.connect(str(db_path))
    dst_conn = sqlite3.connect(str(dest))
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()

    digest = sha256_file(dest)
    logical = compute_logical_state(dest)
    manifest = {
        "backupId": backup_id,
        "backupFilename": dest.name,
        "backupPath": str(dest),
        "createdAtUtc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "createdBy": actor_id,
        "sizeBytes": dest.stat().st_size,
        "sha256": digest,
        "encrypted": False,
        "encryptionPolicyNote": "Unencrypted synthetic backup; encryption requires approved key-management policy.",
        "logicalState": logical,
    }
    manifest_path = dest.with_suffix(".manifest.json")
    fd_m = os.open(str(manifest_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd_m, "w", encoding="utf-8") as mf:
        mf.write(json.dumps(manifest, indent=2))
    manifest["manifestPath"] = str(manifest_path)
    return manifest


def verify_backup_staged(
    backup_path: Path,
    expected_sha256: str,
    expected_db_mode: Optional[str] = None,
    expected_logical_hash: Optional[str] = None,
) -> Dict[str, Any]:
    if not backup_path.exists() or not backup_path.is_file():
        raise ValueError("Backup file does not exist")
    if backup_path.stat().st_size > MAX_BACKUP_BYTES:
        raise ValueError("Backup exceeds maximum allowed size")
    actual_sha = sha256_file(backup_path)
    if actual_sha != expected_sha256:
        raise ValueError(f"Checksum mismatch: expected {expected_sha256}, observed {actual_sha}")

    try:
        conn = sqlite3.connect(f"file:{backup_path}?mode=ro", uri=True)
        try:
            ic = [r[0] for r in conn.execute("PRAGMA integrity_check;").fetchall()]
            if ic != ["ok"]:
                raise ValueError(f"SQLite integrity_check failed: {ic}")
            fk = conn.execute("PRAGMA foreign_key_check;").fetchall()
            if fk:
                raise ValueError(f"SQLite foreign_key_check failed ({len(fk)} violations)")
        finally:
            conn.close()
    except sqlite3.DatabaseError as exc:
        raise ValueError(f"Corrupted SQLite backup: {exc}") from exc

    logical = compute_logical_state(backup_path)
    if logical["schemaVersion"] not in SUPPORTED_SCHEMA_VERSIONS:
        raise ValueError(f"Incompatible schema version: {logical['schemaVersion']}")
    if expected_db_mode and logical["dbMode"] != expected_db_mode:
        raise ValueError(f"Workspace mode mismatch: backup is {logical['dbMode']}, live DB is {expected_db_mode}")
    if not logical["auditChainValid"]:
        raise ValueError("Backup audit hash chain is invalid (OA-G11)")
    if expected_logical_hash and logical["logicalStateHash"] != expected_logical_hash:
        raise ValueError("Logical state hash mismatch against independent expected snapshot")

    return {
        "verified": True,
        "integrityCheck": "ok",
        "foreignKeyCheck": "ok",
        "sha256": actual_sha,
        "logicalState": logical,
    }


def apply_restore_guarded(
    live_db_path: Path,
    backup_dir: Path,
    backup_path: Path,
    expected_sha256: str,
    expected_db_mode: str,
    actor_id: str,
    fault_hook: Optional[Callable[[str], None]] = None,
) -> Dict[str, Any]:
    """Performs staged verification, pre-restore safety snapshot, atomic file replacement,
    post-restore verification, and automatic rollback if replacement fails.
    """
    verified = verify_backup_staged(backup_path, expected_sha256, expected_db_mode=expected_db_mode)
    safety = create_verified_backup(live_db_path, backup_dir, f"{actor_id}:pre-restore-safety")
    staged = live_db_path.with_suffix(".restore_staging")
    shutil.copy2(backup_path, staged)

    try:
        if fault_hook:
            fault_hook("before_atomic_replace")
        # Remove stale WAL/SHM sidecars before atomic replacement
        for ext in ("-wal", "-shm"):
            sidecar = Path(str(live_db_path) + ext)
            if sidecar.exists():
                sidecar.unlink()
        staged.replace(live_db_path)
        if fault_hook:
            fault_hook("after_atomic_replace")
        post_logical = compute_logical_state(live_db_path)
        if post_logical["logicalStateHash"] != verified["logicalState"]["logicalStateHash"]:
            raise ValueError("Post-restore logical state verification failed")
    except BaseException:
        # Automatic rollback from pre-restore safety backup
        if staged.exists():
            staged.unlink()
        shutil.copy2(Path(safety["backupPath"]), live_db_path)
        raise

    return {
        "restored": True,
        "restoredFrom": str(backup_path),
        "preRestoreSafetyBackup": safety["backupPath"],
        "logicalState": post_logical,
    }
