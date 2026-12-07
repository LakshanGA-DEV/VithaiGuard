#!/usr/bin/env bash
# Upgrade dependencies flagged by the dependency audit (security finding S6), then prove nothing broke.
# Run on the owner Mac from a clean checkout of main:
#   cd ~/VithaiGuard/app && bash scripts/upgrade_vulnerable_dependencies.sh
# What it does, stopping at the first failure:
#   1. creates branch deps/security-upgrades
#   2. builds a fresh Python environment (~/vg_venv_up) with the latest backend packages, pins them
#   3. upgrades vite, vitest and @vitejs/plugin-react to their latest releases
#   4. requires pip-audit and npm audit (all dependencies) to report nothing
#   5. regenerates SHA256SUMS.txt, then runs every backend suite and the full owner-host pipeline
#   6. only if everything passed: commits and pushes the branch for review and merge
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"
BRANCH="deps/security-upgrades"
VENV="$HOME/vg_venv_up"
step() { printf '\n=== %s ===\n' "$*"; }
fail() { printf '\nUPGRADE STOPPED: %s\nNothing was committed. Send this output for review.\n' "$*" >&2; exit 1; }

step "0. Preconditions"
[ -z "$(git status --porcelain --untracked-files=no)" ] || fail "tracked files have local changes (run: git status)"
git fetch -q origin
git checkout -q -B "$BRANCH" origin/main

step "1. Fresh backend environment with the latest packages"
rm -rf "$VENV"
python3 -m venv "$VENV"
# shellcheck disable=SC1091
source "$VENV/bin/activate"
python3 -m pip install -q --upgrade pip
python3 -m pip install -q --upgrade fastapi starlette uvicorn pydantic PyYAML jsonschema httpx openpyxl pip-audit
python3 - "$ROOT_DIR/backend/requirements-pydantic2.txt" <<'EOF'
import sys
from importlib.metadata import version
pkgs = ["fastapi", "starlette", "uvicorn", "pydantic", "PyYAML", "jsonschema", "httpx", "openpyxl"]
lines = ["# Backend lockfile (Pydantic 2). Upgraded by scripts/upgrade_vulnerable_dependencies.sh after a clean pip-audit."]
lines += [f"{p}=={version(p)}" for p in pkgs]
open(sys.argv[1], "w").write("\n".join(lines) + "\n")
print("\n".join(lines))
EOF

step "2. Python dependency audit (must be clean)"
python3 -m pip_audit -r backend/requirements-pydantic2.txt || fail "pip-audit still reports vulnerabilities"

step "3. Frontend tool upgrades"
(cd frontend && npm install --save-dev vite@latest vitest@latest @vitejs/plugin-react@latest)
(cd frontend && npm ls vite vitest @vitejs/plugin-react --depth=0) || true

step "4. npm audit, all dependencies (must be clean)"
(cd frontend && npm audit) || fail "npm audit still reports vulnerabilities"

step "5. Regenerate the source manifest"
python3 - <<'EOF'
import hashlib, subprocess
files = sorted(f for f in subprocess.run(["git", "ls-files", "."], capture_output=True, text=True, check=True).stdout.splitlines() if f != "SHA256SUMS.txt")
with open("SHA256SUMS.txt", "w") as out:
    for f in files:
        out.write(f"{hashlib.sha256(open(f, 'rb').read()).hexdigest()}  {f}\n")
print(f"{len(files)} entries")
EOF

step "6. Every backend suite"
bash scripts/run_backend_tests.sh || fail "backend suites failed"

step "7. Full owner-host pipeline (typecheck, unit tests, build, 24 browser tests)"
bash scripts/owner_host_frontend_verify.sh || fail "owner-host pipeline failed"

step "8. Commit and push"
git add backend/requirements-pydantic2.txt frontend/package.json frontend/package-lock.json SHA256SUMS.txt
# Real screenshots from this fully passing run, if VG_DEMO_SCREENSHOTS_DIR pointed at docs/screenshots/app
if [ -d ../docs/screenshots/app ]; then git add ../docs/screenshots/app; fi
git commit -q -m "Upgrade audited dependencies (FastAPI/Starlette, Vite, Vitest)

pip-audit and npm audit clean; all backend suites and the owner-host
pipeline (24 browser tests) passed on the owner Mac.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_011i1KNgqA9jqDGhnzSdpHEr"
git push -u origin "$BRANCH"
printf '\nUPGRADE COMPLETE: branch %s pushed. Use %s from now on (source %s/bin/activate).\n' "$BRANCH" "$VENV" "$VENV"
