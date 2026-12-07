# VithaiGuard v0.8.3 — Installation, Launch & Verification Guide

## 1. Clean-Environment Backend Setup (Python 3.11+, Pydantic 2 Target)
Recommended for owner-device macOS Apple Silicon (arm64) or Linux/Windows:
```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r backend/requirements-pydantic2.txt
```
*(Offline sandbox compatibility: `backend/requirements-sandbox-py311.txt` documents the exact pre-installed Linux Python 3.11 / Pydantic 1.10.4 versions verified in the offline build environment; `backend/app.py` supports both Pydantic 2 and Pydantic 1.x cleanly.)*

## 2. Launch Offline Localhost Application (Canonical CLI)
```bash
# Default operational synthetic profile (whole-packet enforcement active; M1 returns 422 policy explanation):
python3 launcher/start_local.py --demo-profile default --port 8765

# Non-packet synthetic demonstration profile (Astra M1 compatible; isolated data dir):
python3 launcher/start_local.py --demo-profile m1-nonpacket-demo --port 8765

# Explicit isolated data directory:
python3 launcher/start_local.py --demo-profile default --port 8765 --data-dir /path/to/isolated_data
```
- `launcher/launch_vithaiguard.py` and `launcher/VithaiGuard_macOS_Dev_Launcher.command` both delegate directly to `launcher/start_local.py`.
- Each `--demo-profile` uses its own isolated default data directory (`local_data/<demo-profile>`). Attempting to open an existing database with an incompatible `--demo-profile` exits with code `2` (`DEMO_PROFILE_DB_MISMATCH`) without mutating the database.
- The launcher binds strictly to `127.0.0.1`, prints a single-use `Launcher Token`, falls back automatically if the preferred port is occupied, and shuts down cleanly on `SIGINT`/`SIGTERM`.

## 3. Owner-Device Frontend TypeScript/Vite Build & Strict Browser Gate (Owner Release Gate v1.3)
The offline Linux sandbox has outbound internet disabled (see `evidence/SANDBOX_FRONTEND_BUILD_BLOCKER.log`). On an internet-enabled workstation with Node.js 20+:
```bash
cd frontend
npm install          # generates verified package-lock.json
npm run typecheck    # runs tsc --noEmit
npm test             # runs vitest unit tests
npm run build        # runs vite build -> frontend/dist_react/
```
Once `frontend/dist_react/index.html` exists, `launcher/start_local.py` serves `uiMode: "compiled-react"` automatically (otherwise `uiMode: "static-fallback"` from `frontend/static_fallback/`). Run the strict 21-workflow Playwright gate against the running server:
```bash
VG_BASE_URL=http://127.0.0.1:8765 VG_LAUNCHER_TOKEN=<printed_token> npx playwright test tests/playwright_acceptance.spec.ts
```

## 4. Automated Verification Commands (Repository Root)
```bash
# 1. Verify byte-identical Bridge v0.4 + Astra 1.0.0-review manifest (expect 56/56 PASS)
(cd engine/bridge_v04 && python3 verify_manifest.py)

# 2. Run Bridge v0.4 + Astra unit test suite (expect 64/64 PASS)
(cd engine/bridge_v04 && python3 -m unittest discover -s tests -p 'test_*.py')

# 3. Run real CLI subprocess launcher & delivery lifecycle suite (expect 9/9 PASS)
python3 tests/test_v083_launcher_and_delivery.py

# 4. Run OpenAPI 46/46 contract parity closure (expect 46/46 ops, 0 unmet)
python3 tests/test_openapi_contract_closure.py

# 5. Run regression suites (v0.8.2, v0.8.1, v0.7.1, OA-G01..G11, experimental IA-07/IA-08, hardening/benchmarks, HTTP journeys, browser harness)
python3 tests/test_v082_frontend_demo_closure.py
python3 tests/test_v081_integration_closure.py
python3 tests/test_v071_audit_closure.py
python3 tests/test_oa_v06_completion.py
python3 tests/test_experimental_ia07_ia08.py
python3 tests/test_v07_hardening_and_benchmarks.py
python3 tests/run_http_acceptance.py
python3 tests/test_integrated_application.py
python3 tests/test_browser_acceptance.py

# 6. Validate EN/TA localization parity, 160 React keys & 25 [VERIFY] flags
python3 localization/validate_translations.py
```

## 5. Target-OS Delivery Status
- **Apple Silicon macOS (arm64):** Recommended via interpreter-based source delivery (`.venv` + `launcher/start_local.py`). See `docs/MACOS_PACKAGING_AND_UNINSTALL.md` regarding the `sys.executable` frozen PyInstaller worker-dispatch risk.
- **Windows (x64):** Deferred; must be independently verified on Windows hardware.
