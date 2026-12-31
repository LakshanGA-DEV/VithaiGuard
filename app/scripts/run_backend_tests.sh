#!/usr/bin/env bash
# Runs every Python verification suite and prints one PASS/FAIL line per suite.
# Run from anywhere with the backend virtual environment active:
#   source ~/vg_venv/bin/activate && bash scripts/run_backend_tests.sh
# Logs go to a temporary folder outside the repository, so the source manifest stays clean.
set -u
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"
LOG_DIR="$(mktemp -d "${TMPDIR:-/tmp}/vg_backend_tests.XXXXXX")"
export PYTHONDONTWRITEBYTECODE=1

python3 -c "import fastapi, httpx" 2>/dev/null || {
  echo "FastAPI/httpx not found. Activate the backend environment first (see README)." >&2
  exit 2
}

SUITES=(
  "bridge_manifest|cd engine/bridge_v04 && python3 verify_manifest.py"
  "bridge_unit|cd engine/bridge_v04 && python3 -m unittest discover -s tests -p 'test_*.py'"
  "launcher_delivery|python3 tests/test_v083_launcher_and_delivery.py"
  "openapi_contract|python3 tests/test_openapi_contract_closure.py"
  "v082_frontend_demo|python3 tests/test_v082_frontend_demo_closure.py"
  "v081_integration|python3 tests/test_v081_integration_closure.py"
  "v071_audit|python3 tests/test_v071_audit_closure.py"
  "oa_v06_completion|python3 tests/test_oa_v06_completion.py"
  "experimental_ia07_ia08|python3 tests/test_experimental_ia07_ia08.py"
  "v07_hardening|python3 tests/test_v07_hardening_and_benchmarks.py"
  "http_acceptance|python3 tests/run_http_acceptance.py"
  "integrated_application|python3 tests/test_integrated_application.py"
  "browser_acceptance_harness|python3 tests/test_browser_acceptance.py"
  "v090_recovery_boundaries|python3 -m unittest tests/test_v090_transaction_recovery_boundaries.py"
  "v090_owner_pipeline|python3 -m unittest tests/test_v090_owner_host_pipeline.py"
  "v091_math_properties|python3 -m unittest tests/test_v091_math_properties.py"
  "v092_security_hardening|python3 -m unittest -v tests/test_v092_security_hardening.py"
  "v094_audit_fixes|python3 -m unittest -v tests/test_v094_audit_fixes.py"
  "seed_care|python3 -m unittest tests/test_seed_care.py"
  "v088_execution_controls|python3 tests/verify_v088_execution_controls.py"
  "localization|python3 localization/validate_translations.py"
)

pass=0; fail=0
printf '%-28s %s\n' "SUITE" "RESULT"
for entry in "${SUITES[@]}"; do
  name="${entry%%|*}"; cmd="${entry#*|}"
  if (cd "$ROOT_DIR" && bash -c "$cmd") >"$LOG_DIR/$name.log" 2>&1; then
    printf '%-28s PASS\n' "$name"; pass=$((pass + 1))
  else
    printf '%-28s FAIL  (log: %s)\n' "$name" "$LOG_DIR/$name.log"; fail=$((fail + 1))
  fi
done
# The security suite skips its runtime checks if FastAPI is missing; make that visible.
if grep -q "skipped" "$LOG_DIR/v092_security_hardening.log" 2>/dev/null; then
  echo "WARNING: some v0.9.2 runtime security checks were skipped; see $LOG_DIR/v092_security_hardening.log"
fi
find "$ROOT_DIR" -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null
echo "TOTAL: $pass passed, $fail failed. Logs: $LOG_DIR"
# Several suites rewrite their result files in app/evidence/. Keep those results in the log folder
# and restore the committed copies, so the source manifest check in the next step still passes.
changed="$(git -C "$ROOT_DIR" diff --name-only -- evidence 2>/dev/null || true)"
if [ -n "$changed" ]; then
  mkdir -p "$LOG_DIR/evidence"
  while IFS= read -r f; do cp "$(git -C "$ROOT_DIR" rev-parse --show-toplevel)/$f" "$LOG_DIR/evidence/"; done <<< "$changed"
  git -C "$ROOT_DIR" checkout -- evidence
  echo "Fresh evidence files saved to $LOG_DIR/evidence/ (committed copies restored)."
fi
[ "$fail" -eq 0 ]
