# VithaiGuard v0.5.0 — Requirements & Defect Traceability Matrix

| Requirement / Defect ID | Implementation Location | Automated Verification | Verified Status |
| :--- | :--- | :--- | :--- |
| `IA-L01` (Auth on `/v1/snapshot`) | `backend/app.py` (`get_snapshot`), `backend/security.py` | `tests/test_integrated_application.py` | **PASS** |
| `IA-L02` (Read-only snapshot clock/state) | `backend/app.py` (`get_snapshot` per-request `asOfDate`) | `tests/test_integrated_application.py` | **PASS** |
| `IA-L03` (Loopback Host/Origin/CSRF) | `backend/app.py` middleware, `backend/security.py` | `tests/test_integrated_application.py` | **PASS** |
| `IA-L04` (Reject zero/invalid germination) | `backend/app.py` (`POST /v1/tests`), v0.2.1 DB CHECKs | `tests/test_integrated_application.py` | **PASS** |
| `IA-L05` (Immutable contractual loan terms) | `engine/bridge_v04/upstream/neon/PROVISIONAL_DATABASE_SCHEMA.sql` | `tests/test_integrated_application.py` | **PASS** |
| `IA-01`..`IA-06`, `IA-09`..`IA-11` | `backend/app.py` + `engine/bridge_v04/ledger_bridge.py` | `tests/run_http_acceptance.py` | **PASS (9/9)** |
| `IA-07` (Return settlement / `C05`) | `backend/app.py` (`POST /v1/returns` fail-closed `422`) | `tests/run_http_acceptance.py` | **BLOCKED (Policy C05)** |
| `IA-08` (Loss / partial continuation `B-PART`) | `engine/bridge_v04/partial_candidate/` (isolated) | `tests/run_http_acceptance.py` | **BLOCKED (Policy B-PART)** |
| `IA-12` (Import provenance isolation) | `backend/import_export.py`, `backend/app.py` (`/v1/imports/*`) | `tests/run_http_acceptance.py` | **PASS** |
| M1–M4 Unchanged Astra Engine | `engine/bridge_v04/` (`56/56` manifest, `64/64` unit tests) | `verify_manifest.py`, `unittest`, `test_integrated_application.py` | **PASS** |
| Bilingual EN/TA + 15 Astra Codes + Offline Fonts | `localization/{en.json,ta.json}`, `frontend/dist/fonts/` | `localization/validate_translations.py`, `test_integrated_application.py` | **PASS** (`19` `[VERIFY]`) |
| Backup, Read-Only Verify & Admin Restore | `backend/recovery.py`, `backend/app.py` (`/v1/recovery/*`) | `tests/test_integrated_application.py` | **PASS** |
| React/TS Vite Build & Target-OS Packaging | `frontend/src/`, `launcher/` | `tests/test_integrated_application.py` | **SKIP (Offline Linux Sandbox)** |
