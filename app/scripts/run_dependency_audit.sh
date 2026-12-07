#!/usr/bin/env bash
# Dependency vulnerability audit (security finding S6). Needs internet access.
#   source ~/vg_venv/bin/activate && bash scripts/run_dependency_audit.sh
# pip-audit is installed into the active virtual environment, never into system Python.
set -u
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
status=0

echo "=== npm audit (frontend, production dependencies) ==="
(cd "$ROOT_DIR/frontend" && npm audit --omit=dev) || status=1
echo "=== npm audit (frontend, all dependencies incl. build/test tools) ==="
(cd "$ROOT_DIR/frontend" && npm audit) || echo "(dev-only advisories above do not ship in the built UI; review them anyway)"

echo "=== pip-audit (backend requirements) ==="
if [ -z "${VIRTUAL_ENV:-}" ]; then
  echo "Activate the backend virtual environment first, so pip-audit is not installed into system Python." >&2
  exit 2
fi
python3 -m pip install --quiet pip-audit
python3 -m pip_audit -r "$ROOT_DIR/backend/requirements-pydantic2.txt" || status=1

echo "=== RESULT: $([ $status -eq 0 ] && echo 'no known vulnerabilities in shipped dependencies' || echo 'vulnerabilities reported above; record them in docs/engineering/SECURITY_REVIEW.md') ==="
exit $status
