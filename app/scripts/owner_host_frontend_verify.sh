#!/usr/bin/env bash
# VithaiGuard v0.9.2 — Canonical Portable Owner-Host Verification Pipeline (macOS Apple Silicon, Linux, Windows/Git Bash)
# Zero GNU sha256sum dependency; uses portable scripts/verify_source_manifest.py.
# Executes: Fail-Closed Preflight -> Pre-Run Source Integrity -> npm ci -> tsc -> Vitest -> Vite Build
# -> Live Served Asset Hash Proof -> Playwright Chromium -> Both Profiles (24 Mandatory Reviewed Cases)
# -> Post-Run Source Integrity -> Sanitized Evidence Export (retained even on failure without false PASS).
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT_DIR="$ROOT_DIR/evidence/owner_host"
SANITIZED_ZIP="$ROOT_DIR/evidence/VithaiGuard_v0.9.2_Owner_Host_Evidence_Sanitized.zip"
rm -rf "$OUT_DIR"
mkdir -p "$OUT_DIR"

EXECUTION_ATTEMPT_ID="vg-v092-$(date -u +%Y%m%dT%H%M%SZ)-$$"
PRE_MANIFEST_SHA=""
CURRENT_STAGE="init"
VERDICT="IN_PROGRESS"
FINAL_EXIT=0

write_run_summary() {
  local exit_code="$1"
  local final_verdict="$2"
  local failed_stage="$3"
  if command -v python3 >/dev/null 2>&1; then
    python3 - << 'EOF' "$OUT_DIR/RUN_SUMMARY.json" "$EXECUTION_ATTEMPT_ID" "$PRE_MANIFEST_SHA" "$exit_code" "$final_verdict" "$failed_stage"
import json, platform, sys
from datetime import datetime, timezone
from pathlib import Path

out_path, attempt_id, manifest_sha, code_s, verdict, stage = sys.argv[1:7]
payload = {
    "candidateVersion": "v0.9.2",
    "executionAttemptId": attempt_id,
    "candidateManifestSha256": manifest_sha or None,
    "completedAtUtc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "os": platform.system(),
    "arch": platform.machine(),
    "verdict": verdict,
    "failedStage": None if verdict == "PASS" else stage,
    "exitCode": int(code_s),
}
Path(out_path).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
EOF
  fi
}

cleanup_and_export() {
  local rc=$?
  set +e
  if [ "$rc" -ne 0 ]; then
    if [ "$CURRENT_STAGE" = "preflight" ]; then
      VERDICT="BLOCKED_PREFLIGHT"
    else
      VERDICT="FAILED"
    fi
    FINAL_EXIT="$rc"
  else
    VERDICT="PASS"
    FINAL_EXIT=0
  fi

  write_run_summary "$FINAL_EXIT" "$VERDICT" "$CURRENT_STAGE"

  if [ -n "$PRE_MANIFEST_SHA" ] && command -v python3 >/dev/null 2>&1; then
    python3 "$ROOT_DIR/scripts/verify_source_manifest.py" \
      --root "$ROOT_DIR" \
      --expected-manifest-sha256 "$PRE_MANIFEST_SHA" \
      --allow-generated \
      --out "$OUT_DIR/manifest_post.json" >/dev/null 2>&1
    local post_rc=$?
    if [ "$post_rc" -ne 0 ] && [ "$FINAL_EXIT" -eq 0 ]; then
      VERDICT="FAILED"
      CURRENT_STAGE="manifest_post"
      FINAL_EXIT=1
      write_run_summary "$FINAL_EXIT" "$VERDICT" "$CURRENT_STAGE"
    fi
  fi

  if command -v python3 >/dev/null 2>&1; then
    bash "$ROOT_DIR/scripts/export_sanitized_evidence.sh" \
      "$OUT_DIR" \
      "$SANITIZED_ZIP" \
      "$ROOT_DIR/evidence/playwright_artifacts" \
      "$PRE_MANIFEST_SHA" \
      "$EXECUTION_ATTEMPT_ID" || true
  fi

  echo "=== OWNER-HOST RUN FINISHED: verdict=$VERDICT stage=$CURRENT_STAGE exit_code=$FINAL_EXIT ==="
  exit "$FINAL_EXIT"
}

trap cleanup_and_export EXIT

CURRENT_STAGE="preflight"
echo "=== 0. Fail-Closed Runtime Preflight (Node.js >= 20 LTS, npm, Python >= 3.11 & Backend Deps) ==="
if ! command -v python3 >/dev/null 2>&1; then
  echo "FAIL_PREFLIGHT: python3 is not installed (Python >= 3.11 required)." | tee "$OUT_DIR/preflight.log"
  exit 2
fi
if ! command -v node >/dev/null 2>&1; then
  echo "FAIL_PREFLIGHT: node is not installed (Node.js >= 20 LTS required)." | tee "$OUT_DIR/preflight.log"
  exit 2
fi
if ! command -v npm >/dev/null 2>&1; then
  echo "FAIL_PREFLIGHT: npm is not installed." | tee "$OUT_DIR/preflight.log"
  exit 2
fi

NODE_VER="$(node -v)"
NODE_MAJOR="$(node -p 'Number(process.versions.node.split(".")[0])')"
NPM_VER="$(npm -v)"
PY_VER="$(python3 -V 2>&1)"
PY_OK="$(python3 -c 'import sys; print(1 if sys.version_info >= (3, 11) else 0)')"
OS_NAME="$(uname -s)"
ARCH_NAME="$(uname -m)"

{
  echo "execution_attempt_id=$EXECUTION_ATTEMPT_ID"
  echo "timestamp_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "node_version=$NODE_VER"
  echo "node_major=$NODE_MAJOR"
  echo "npm_version=$NPM_VER"
  echo "python_version=$PY_VER"
  echo "python_ge_311=$PY_OK"
  echo "os=$OS_NAME"
  echo "arch=$ARCH_NAME"
} | tee "$OUT_DIR/preflight.log"

if [ "$NODE_MAJOR" -lt 20 ]; then
  echo "FAIL_PREFLIGHT: Detected Node $NODE_VER (< 20). Node.js >= 20 LTS is required. Aborting before npm ci." | tee -a "$OUT_DIR/preflight.log"
  exit 2
fi
if [ "$PY_OK" -ne 1 ]; then
  echo "FAIL_PREFLIGHT: Detected $PY_VER (< 3.11). Python >= 3.11 is required. Aborting." | tee -a "$OUT_DIR/preflight.log"
  exit 2
fi

echo "=== 0a. Backend Python Dependency Verification ==="
python3 - << 'EOF' "$ROOT_DIR" 2>&1 | tee "$OUT_DIR/backend_deps.log"
import importlib, sqlite3, sys
from pathlib import Path
root = Path(sys.argv[1])
sys.path.insert(0, str(root))
for mod in ("sqlite3", "http.server", "json", "zipfile", "backend.app", "launcher.start_local"):
    importlib.import_module(mod)
print(f"BACKEND_DEPS_OK: python={sys.version.split()[0]} sqlite={sqlite3.sqlite_version}")
EOF

CURRENT_STAGE="manifest_pre"
echo "=== 0b. Pre-Execution Portable Complete Source Manifest Integrity Check ==="
python3 "$ROOT_DIR/scripts/verify_source_manifest.py" \
  --root "$ROOT_DIR" \
  --allow-generated \
  --out "$OUT_DIR/manifest_pre.json"

PRE_MANIFEST_SHA="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["manifest_sha256"])' "$OUT_DIR/manifest_pre.json")"

python3 - << 'EOF' "$ROOT_DIR" "$OUT_DIR/HOST_ENVIRONMENT_PRE.json" "$EXECUTION_ATTEMPT_ID" "$PRE_MANIFEST_SHA"
import hashlib, json, platform, subprocess, sys
from pathlib import Path
root, out, attempt_id, manifest_sha = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4]
lock = root / "frontend" / "package-lock.json"
pkg = root / "frontend" / "package.json"
env_info = {
    "candidate_version": "v0.9.2",
    "execution_attempt_id": attempt_id,
    "node": subprocess.check_output(["node", "-v"], text=True).strip(),
    "npm": subprocess.check_output(["npm", "-v"], text=True).strip(),
    "python": platform.python_version(),
    "os": platform.system(),
    "os_release": platform.release(),
    "arch": platform.machine(),
    "package_json_sha256": hashlib.sha256(pkg.read_bytes()).hexdigest() if pkg.exists() else None,
    "package_lock_sha256": hashlib.sha256(lock.read_bytes()).hexdigest() if lock.exists() else None,
    "manifest_sha256": manifest_sha,
}
Path(out).write_text(json.dumps(env_info, indent=2) + "\n", encoding="utf-8")
print("Recorded pre-execution host identity:", json.dumps(env_info))
EOF

cd "$ROOT_DIR/frontend"

CURRENT_STAGE="npm_ci"
echo "=== 1. Clean Deterministic Install (npm ci — preserving reviewed lockfile) ==="
npm ci --no-audit --no-fund 2>&1 | tee "$OUT_DIR/npm_ci.log"

CURRENT_STAGE="typecheck"
echo "=== 2a. Full TypeScript Typecheck ==="
npm run typecheck 2>&1 | tee "$OUT_DIR/typecheck.log"

CURRENT_STAGE="vitest"
echo "=== 2b. Complete Vitest Execution ==="
npm test 2>&1 | tee "$OUT_DIR/vitest.log"

CURRENT_STAGE="vite_build"
echo "=== 3. Fresh Vite Production Build (-> frontend/dist_react/) & Live Served Asset Byte-Identity Proof ==="
rm -rf dist_react
npm run build 2>&1 | tee "$OUT_DIR/vite_build.log"
test -f dist_react/index.html

CURRENT_STAGE="live_asset_verify"
python3 - << 'EOF' "$ROOT_DIR" "$OUT_DIR/DIST_REACT_ASSET_HASHES.json"
import hashlib, json, re, socket, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path

root, out = Path(sys.argv[1]), Path(sys.argv[2])
dist = root / "frontend" / "dist_react"
disk_assets = {}
for f in sorted(p for p in dist.rglob("*") if p.is_file()):
    rel = f.relative_to(dist).as_posix()
    disk_assets[rel] = {"bytes": f.stat().st_size, "sha256": hashlib.sha256(f.read_bytes()).hexdigest()}
assert "index.html" in disk_assets, "Missing dist_react/index.html"

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
    s.bind(("127.0.0.1", 0))
    free_port = int(s.getsockname()[1])
assert free_port > 0, "Failed to allocate nonzero loopback port"

with tempfile.TemporaryDirectory(prefix="vg_asset_verify_") as td:
    log_path = Path(td) / "launcher.log"
    log_fh = log_path.open("w", encoding="utf-8")
    proc = subprocess.Popen(
        [
            sys.executable,
            "-u",
            str(root / "launcher" / "start_local.py"),
            "--data-dir", td,
            "--demo-profile", "default",
            "--port", str(free_port),
        ],
        cwd=str(root),
        stdout=log_fh,
        stderr=subprocess.STDOUT,
    )
    base_url = ""
    try:
        t0 = time.time()
        while time.time() - t0 < 20:
            if log_path.exists():
                m = re.search(r"http://127\.0\.0\.1:(\d+)", log_path.read_text(encoding="utf-8", errors="replace"))
                if m and int(m.group(1)) > 0:
                    base_url = m.group(0)
                    break
            if proc.poll() is not None:
                break
            time.sleep(0.1)
        log_fh.close()
        assert base_url, "Failed to start launcher for live asset hash verification"

        health = None
        for _ in range(40):
            try:
                with urllib.request.urlopen(f"{base_url}/v1/health", timeout=5) as r:
                    health = json.loads(r.read().decode("utf-8"))
                    break
            except Exception:
                time.sleep(0.15)
        assert health and health.get("uiMode") == "compiled-react", f"Expected compiled-react, got {health}"
        assert health.get("dbMode") == "SYNTHETIC_ISOLATED", f"Expected SYNTHETIC_ISOLATED, got {health}"

        live_verified = {}
        for rel, info in disk_assets.items():
            # Vite base is "/static/" and the backend mounts dist_react at /static; index.html is served at "/".
            url = f"{base_url}/" if rel == "index.html" else f"{base_url}/static/{rel}"
            with urllib.request.urlopen(url, timeout=5) as resp:
                body = resp.read()
                live_sha = hashlib.sha256(body).hexdigest()
                assert live_sha == info["sha256"], f"Served asset mismatch for {rel}: disk={info['sha256']} live={live_sha}"
                live_verified[rel] = {"bytes": len(body), "sha256": live_sha, "served_exact_match": True}
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)

Path(out).write_text(
    json.dumps({"uiMode": "compiled-react", "port": free_port, "asset_count": len(live_verified), "assets": live_verified}, indent=2) + "\n",
    encoding="utf-8",
)
print(f"Verified {len(live_verified)} live served dist_react assets byte-for-byte against disk on port {free_port}.")
EOF

CURRENT_STAGE="playwright_install"
echo "=== 4. Playwright Chromium Install ==="
npx playwright install chromium 2>&1 | tee "$OUT_DIR/playwright_install.log"

for PROFILE in default m1-nonpacket-demo; do
  SAFE_PROF="${PROFILE//-/_}"
  PROF_OUT="$OUT_DIR/profiles/$SAFE_PROF"
  rm -rf "$PROF_OUT"
  mkdir -p "$PROF_OUT"

  CURRENT_STAGE="playwright_discovery_${SAFE_PROF}"
  echo "=== 5a. Profile-Specific Structured Playwright Discovery ($PROFILE) ==="
  VG_EXPECT_PROFILE="$PROFILE" \
    npx playwright test --project=chromium --list --reporter=json > "$PROF_OUT/discovery.json"

  CURRENT_STAGE="playwright_e2e_${SAFE_PROF}"
  echo "=== 5b. Strict Compiled-React E2E Execution ($PROFILE) ==="
  PLAYWRIGHT_JSON_OUTPUT_NAME="$PROF_OUT/report.json" \
    VG_MANAGED_LAUNCHER=1 \
    VG_EXPECT_PROFILE="$PROFILE" \
    npx playwright test --project=chromium --reporter=json,line 2>&1 | tee "$PROF_OUT/e2e.log"

  CURRENT_STAGE="playwright_reconcile_${SAFE_PROF}"
  echo "=== 5c. Complete Reviewed Mandatory Test Identity & Per-Attempt Reconciliation ($PROFILE) ==="
  python3 - << 'EOF' "$PROF_OUT/discovery.json" "$PROF_OUT/report.json" "$PROF_OUT/reconciliation.json" "$PROFILE"
import json, sys
from pathlib import Path

MANDATORY_REVIEWED_TITLES = [
    "01. Verify compiled-react health, profile, asset hashes, and zero fallback",
    "02. Single-use launcher exchange, runtime credential bootstrap, and administrator unlock",
    "03. Bilingual English <-> Tamil switching, Tamil Unicode rendering, and 25 VERIFY flags",
    "04. Register non-packet variety, record receipt, and record quality test with atomic sample deduction",
    "05. Persistent logical adjustment identity: exact 200 replay, 409 conflict, tab remount, reload, ambiguous transport reconcile, and admin reversal",
    "06. Exact fixture-specific Astra M1, M3, M4 mathematical verification",
    "07. Exact M2 allocation: exact issued totals, reserve protection, linked loans, exact replay, and 409 stale conflict",
    "08. Genuine CSV and XLSX browser upload, preview, commit, stale/invalid rejection, and downloaded CSV verification",
    "09. Complete typed SQLite backup, post-backup mutation, guarded restore, and independent oracle comparison",
    "10. Authenticated C05 policy enforcement (exact 422 UNAPPROVED_POLICY_C05) + separate invalid-CSRF control (403 CSRF_INVALID)",
    "11. Keyboard navigation, focus management, ARIA announcements, and responsive viewport",
    "12. Mandatory real process restart: navigate to new baseUrl, verify old-session invalidation vs origin change, and confirm DB persistence",
]

disc_path, rpt_path, out_path, profile = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
disc = json.loads(Path(disc_path).read_text(encoding="utf-8"))
rpt = json.loads(Path(rpt_path).read_text(encoding="utf-8"))

def collect_structured(root_obj, *, require_results: bool):
    entries = []
    seen = set()
    def walk(suite, trail, inherited_file):
        cur_file = suite.get("file") or inherited_file or ""
        title = suite.get("title") or ""
        next_trail = trail + ([title] if title else [])
        for spec in suite.get("specs", []):
            spec_file = spec.get("file") or cur_file
            spec_title = spec.get("title") or ""
            tests = spec.get("tests") or []
            assert len(tests) >= 1, f"Spec has zero test entries: {spec_file} :: {spec_title}"
            for t in tests:
                proj = t.get("projectName") or t.get("projectId") or "chromium"
                full_id = f"{spec_file} :: {' > '.join(next_trail)} :: {spec_title} :: {proj}"
                assert full_id not in seen, f"DUPLICATE structured test identity detected: {full_id}"
                seen.add(full_id)
                rec = {
                    "id": full_id,
                    "file": spec_file,
                    "suitePath": next_trail,
                    "title": spec_title,
                    "project": proj,
                    "expectedStatus": t.get("expectedStatus"),
                    "status": t.get("status"),
                }
                if require_results:
                    attempts = t.get("results") or []
                    assert len(attempts) == 1, f"Expected exactly 1 execution attempt (no retries/flaky) for {full_id}, got {len(attempts)}"
                    attempt_statuses = [a.get("status") for a in attempts]
                    rec["attemptCount"] = len(attempts)
                    rec["attemptStatuses"] = attempt_statuses
                    assert t.get("status") == "expected", f"Non-expected test status for {full_id}: {t.get('status')}"
                    assert attempt_statuses == ["passed"], f"Non-passed attempt outcome for {full_id}: {attempt_statuses}"
                entries.append(rec)
        for sub in suite.get("suites", []):
            walk(sub, next_trail, cur_file)
    for s in root_obj.get("suites", []):
        walk(s, [], s.get("file") or "")
    return entries

discovered = collect_structured(disc, require_results=False)
executed = collect_structured(rpt, require_results=True)

assert len(discovered) >= 12, f"Expected at least 12 discovered mandatory cases for {profile}, got {len(discovered)}"
disc_ids = [e["id"] for e in discovered]
exec_ids = [e["id"] for e in executed]
assert disc_ids == exec_ids, f"Structured identity mismatch for {profile}"

exec_titles = {e["title"] for e in executed}
missing_mandatory = [t for t in MANDATORY_REVIEWED_TITLES if t not in exec_titles]
assert not missing_mandatory, f"Missing mandatory reviewed Playwright cases for {profile}: {missing_mandatory}"

stats = rpt.get("stats", {})
assert stats.get("expected", 0) == len(discovered), f"Expected stats.expected=={len(discovered)}, got {stats}"
assert stats.get("unexpected", 0) == 0 and stats.get("skipped", 0) == 0 and stats.get("flaky", 0) == 0, f"Unexpected stats: {stats}"

summary = {
    "profile": profile,
    "discoveredCount": len(discovered),
    "executedCount": len(executed),
    "mandatoryReviewedCount": len(MANDATORY_REVIEWED_TITLES),
    "allMandatoryReviewedPresent": True,
    "exactOrderAndIdentityMatch": True,
    "duplicateEntriesRejected": True,
    "allAttemptsPassedSingleRun": True,
    "stats": stats,
    "structuredIdentities": executed,
}
Path(out_path).write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
print(f"Profile {profile}: {len(executed)}/{len(discovered)} structured test identities (12/12 mandatory reviewed) reconciled cleanly.")
EOF
done

CURRENT_STAGE="manifest_post"
echo "=== 6. Post-Execution Portable Complete Source Manifest Check ==="
python3 "$ROOT_DIR/scripts/verify_source_manifest.py" \
  --root "$ROOT_DIR" \
  --expected-manifest-sha256 "$PRE_MANIFEST_SHA" \
  --allow-generated \
  --out "$OUT_DIR/manifest_post.json"
