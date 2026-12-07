# VithaiGuard v0.7.0 — Integrated System Architecture

- **Frontend (`frontend/`):** Offline-first "Vithai Intelligence" UI (v0.9.3 sidebar shell and dashboard) (`frontend/src/` React/TypeScript source built by Vite into `frontend/dist_react/`, plus the no-build `frontend/static_fallback/` UI, `package.json`, `tsconfig.json`, `vite.config.ts`, local OFL NotoSansTamil TTF fonts).
- **Backend (`backend/`):** Localhost-only FastAPI application (`app.py`, `security.py`, `domain_integrity.py`, `migrations.py`, `import_export.py`, `recovery.py`, `v06_routes.py`, `experimental_policies.py`).
- **Database:** Authoritative Neon v0.2.1 SQLite DDL (20 tables, 128 triggers, WAL mode, strict foreign keys, integer-gram mass ledger, immutable contractual loan obligations, SHA-256 hash-chained `audit_events`) plus opt-in rollback-safe `0.2.2-candidate-oa-g01` migration.
- **Mathematical Engine (`engine/bridge_v04/`):** Byte-identical Integration Bridge v0.4 wrapping unchanged Astra 6.2 `1.0.0-review` M1–M4 engine (`56/56` manifest verified, `64/64` unit tests passing, holdout seeds `1000`–`1099` untouched).
