# VithaiGuard v0.8.3 — Platform Verification Matrix

| Platform | Runtime / Build Scope | Status | Evidence / Blocker |
|---|---|---|---|
| **Linux x86_64 (Offline Sandbox)** | FastAPI + SQLite 3.40.1 + Astra M1–M4 (`1.0.0-review`) + Bridge v0.4 (`57/57` byte-identical) + WS1/WS2/WS3/WS5 CLI Launcher (`9/9`) + Security + Recovery + Benchmarks | **VERIFIED** | Independent probes (`54/54` Closure, `30/30` Adjustments, `5/5` Restart, `6/6` Approval Race) + all maintained suites passing (`0 FAIL`) |
| **Linux x86_64 Headless Chromium** | Real Chromium DOM rendering & strict 21-workflow `playwright_acceptance.spec.ts` | **BLOCKED_BY_SANDBOX_POLICY** | Enterprise Chrome `URLBlocklist` blocks `127.0.0.1`, `localhost`, and `file://` in sandbox; strict compiled-React spec ready for unblocked host |
| **React/TypeScript Build (`tsc`/`vite`/`vitest`)** | `npm install && npm run typecheck && npm test && npm run build` -> `frontend/dist_react/` | **BLOCKED_OFFLINE_SANDBOX** | Outbound internet disabled; no `node_modules` (`evidence/SANDBOX_FRONTEND_BUILD_BLOCKER.log`, `evidence/FRONTEND_BUILD_STATUS.json`). Zero fabricated lockfile or dist |
| **macOS Apple Silicon (arm64)** | Interpreter-based source delivery & Owner Release Gate v1.3 | **NOT_EXECUTED_TARGET_REQUIRED** | Must be verified on Apple Silicon hardware; frozen PyInstaller blocked by `sys.executable` worker-dispatch risk (`docs/MACOS_PACKAGING_AND_UNINSTALL.md`) |
| **Windows 10/11 (x64)** | Native delivery & browser QA | **NOT_EXECUTED_DEFERRED** | Deferred until independent Windows testing |
