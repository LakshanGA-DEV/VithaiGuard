# VithaiGuard v0.7.0 — Administrator, Backup, Restore & Migration Guide

## Verified Backups
- Unlock the `administrator` role and trigger `POST /v1/recovery/backup` (or **Create Backup** in Reports & System).
- Backups use SQLite online backup API under WAL mode: active uncommitted write transactions on other connections are excluded so backups capture strictly committed state.
- Every backup records SHA-256 checksum, `PRAGMA integrity_check`, `PRAGMA foreign_key_check`, `dbMode`, and logical state digest.

## Staged Verification & Guarded Restore
- `POST /v1/recovery/verify` validates checksum, SQLite integrity, foreign keys, workspace mode (`SYNTHETIC_ISOLATED`), and audit chain in read-only staged mode.
- `POST /v1/recovery/restore` automatically creates a pre-restore safety backup and rolls back cleanly if any verification or replacement step fails.

## Rollback-Safe OA-G01 Candidate Migration
- `POST /v1/admin/migrate-oa-g01` is opt-in and backed by a pre-migration snapshot; interrupted migrations roll back automatically without leaving partial schema changes.
