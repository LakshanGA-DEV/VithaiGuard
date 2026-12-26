# VithaiGuard v0.7.0 — Quick-Start & Reproducible Installation Guide

**Shortest way:** from the repository root run `python3 start.py` (Windows: `py start.py`). It prepares everything, starts the app and opens the browser. The manual steps are below.

## Prerequisites
- Python 3.11+ (tested on Python 3.11.2, SQLite 3.40.1)
- For optional React/TypeScript rebuild on owner machine: Node.js 18+ and `npm`

## Backend Installation (Offline / Reproducible)
```bash
python3 -m venv .venv
source .venv/bin/activate
# Pydantic 2 target:
pip install -r backend/requirements-pydantic2.txt
# Or Linux sandbox Pydantic 1.x pin:
pip install -r backend/requirements-sandbox-py311.txt
```

## Running the Localhost Server (Synthetic Candidate Mode)
```bash
python3 launcher/start_local.py
```
The launcher binds strictly to `127.0.0.1`, prints a single-use `launcherToken`, and serves the offline Earth & Harvest interface with bundled OFL NotoSansTamil fonts.

## Running Verification Suites
```bash
python3 engine/bridge_v04/verify_manifest.py
python3 -m unittest discover -s engine/bridge_v04/tests -v
python3 tests/run_http_acceptance.py
python3 tests/test_integrated_application.py
python3 tests/test_oa_v06_completion.py
python3 tests/test_experimental_ia07_ia08.py
python3 tests/test_browser_acceptance.py
python3 tests/test_v07_hardening_and_benchmarks.py
python3 localization/validate_translations.py
```
