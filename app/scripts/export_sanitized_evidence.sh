#!/usr/bin/env bash
# VithaiGuard v0.9.0 — Allowlisted Sanitized Owner-Host Evidence Export
# Exports ONLY reviewed text/JSON logs & reports (including all 8 profile files),
# rejects symlinks & path traversal, excludes databases/binary screenshots/raw traces,
# redacts authentication secrets, and binds output to candidate & execution attempt identity.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC_DIR="${1:-$ROOT_DIR/evidence/owner_host}"
OUT_ZIP="${2:-$ROOT_DIR/evidence/VithaiGuard_v0.9.0_Owner_Host_Evidence_Sanitized.zip}"
ART_DIR="${3:-$ROOT_DIR/evidence/playwright_artifacts}"
CANDIDATE_MANIFEST_SHA="${4:-}"
EXECUTION_ATTEMPT_ID="${5:-}"

python3 - << 'EOF' "$ROOT_DIR" "$SRC_DIR" "$ART_DIR" "$OUT_ZIP" "$CANDIDATE_MANIFEST_SHA" "$EXECUTION_ATTEMPT_ID"
import hashlib
import json
import os
import re
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

root_dir = Path(sys.argv[1]).resolve()
src_dir = Path(sys.argv[2]).resolve()
art_dir = Path(sys.argv[3]).resolve()
out_zip = Path(sys.argv[4]).resolve()
candidate_manifest_sha = sys.argv[5].strip()
execution_attempt_id = sys.argv[6].strip()

ALLOWED_OWNER_FILES = [
    "preflight.log",
    "backend_deps.log",
    "manifest_pre.json",
    "manifest_post.json",
    "HOST_ENVIRONMENT_PRE.json",
    "DIST_REACT_ASSET_HASHES.json",
    "RUN_SUMMARY.json",
    "npm_ci.log",
    "typecheck.log",
    "vitest.log",
    "vite_build.log",
    "playwright_install.log",
    "profiles/default/discovery.json",
    "profiles/default/report.json",
    "profiles/default/reconciliation.json",
    "profiles/default/e2e.log",
    "profiles/m1_nonpacket_demo/discovery.json",
    "profiles/m1_nonpacket_demo/report.json",
    "profiles/m1_nonpacket_demo/reconciliation.json",
    "profiles/m1_nonpacket_demo/e2e.log",
]

REQUIRED_PROFILE_FILES = [
    "profiles/default/discovery.json",
    "profiles/default/report.json",
    "profiles/default/reconciliation.json",
    "profiles/default/e2e.log",
    "profiles/m1_nonpacket_demo/discovery.json",
    "profiles/m1_nonpacket_demo/report.json",
    "profiles/m1_nonpacket_demo/reconciliation.json",
    "profiles/m1_nonpacket_demo/e2e.log",
]

REDACT = [
    (re.compile(r"(Launcher token\s*[:=]\s*)[A-Za-z0-9._~+/=-]+", re.I), r"\1[REDACTED]"),
    (re.compile(r"(launcherToken[\"']?\s*[:=]\s*[\"']?)[A-Za-z0-9._~+/=-]+", re.I), r"\1[REDACTED]"),
    (re.compile(r"(X-VG-CSRF[\"']?\s*[:=]\s*[\"']?)[A-Za-z0-9._~+/=-]+", re.I), r"\1[REDACTED]"),
    (re.compile(r"(csrfToken[\"']?\s*[:=]\s*[\"']?)[A-Za-z0-9._~+/=-]+", re.I), r"\1[REDACTED]"),
    (re.compile(r"(vg_session=)[^;\s\"']+", re.I), r"\1[REDACTED]"),
    (re.compile(r"(Authorization[\"']?\s*[:=]\s*[\"']?Bearer\s+)[A-Za-z0-9._~+/=-]+", re.I), r"\1[REDACTED]"),
    (re.compile(r"((?:Set-)?Cookie[\"']?\s*[:=]\s*[\"']?)[^\r\n\"']+", re.I), r"\1[REDACTED]"),
    (re.compile(r"(credential[\"']?\s*[:=]\s*[\"']?)[^\"',\s}]+", re.I), r"\1[REDACTED]"),
    (re.compile(r"(password[\"']?\s*[:=]\s*[\"']?)[^\"',\s}]+", re.I), r"\1[REDACTED]"),
]


def has_symlink_component(base: Path, rel_posix: str) -> bool:
    cur = base
    if cur.is_symlink():
        return True
    for part in Path(rel_posix).parts:
        cur = cur / part
        if cur.is_symlink():
            return True
    return False


def is_safe_regular_file(base: Path, rel_posix: str) -> tuple[bool, str]:
    if rel_posix.startswith("/") or ".." in Path(rel_posix).parts:
        return False, "path_traversal"
    if has_symlink_component(base, rel_posix):
        return False, "symlink_rejected"
    target = base / rel_posix
    if not target.exists():
        return False, "missing"
    if not target.is_file():
        return False, "not_regular_file"
    try:
        target.resolve().relative_to(base.resolve())
    except ValueError:
        return False, "outside_base_dir"
    return True, "ok"


def redact_text(raw: str) -> str:
    txt = raw
    for pat, rep in REDACT:
        txt = pat.sub(rep, txt)
    return txt


if not candidate_manifest_sha:
    sums_path = root_dir / "SHA256SUMS.txt"
    if sums_path.is_file() and not sums_path.is_symlink():
        candidate_manifest_sha = hashlib.sha256(sums_path.read_bytes()).hexdigest()

if not execution_attempt_id:
    env_pre = src_dir / "HOST_ENVIRONMENT_PRE.json"
    if env_pre.is_file() and not env_pre.is_symlink():
        try:
            execution_attempt_id = str(json.loads(env_pre.read_text(encoding="utf-8")).get("execution_attempt_id", ""))
        except Exception:
            execution_attempt_id = ""
    if not execution_attempt_id:
        execution_attempt_id = f"export-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"

exported_files: dict[str, str] = {}
missing_expected: list[str] = []
rejected_entries: list[dict[str, str]] = []
excluded_unreviewed: list[str] = []

out_zip.parent.mkdir(parents=True, exist_ok=True)

# Detect symlinks / unreviewed files inside src_dir for audit visibility (never exported)
allowed_set = set(ALLOWED_OWNER_FILES)
if src_dir.exists() and not src_dir.is_symlink():
    for dp, dns, fns in os.walk(src_dir, followlinks=False):
        dp_path = Path(dp)
        kept = []
        for d in sorted(dns):
            full_d = dp_path / d
            rel_d = full_d.relative_to(src_dir).as_posix()
            if full_d.is_symlink():
                rejected_entries.append({"path": f"owner_host/{rel_d}", "reason": "symlink_dir_rejected"})
            else:
                kept.append(d)
        dns[:] = kept
        for fn in sorted(fns):
            full_f = dp_path / fn
            rel_f = full_f.relative_to(src_dir).as_posix()
            if full_f.is_symlink():
                rejected_entries.append({"path": f"owner_host/{rel_f}", "reason": "symlink_file_rejected"})
            elif rel_f not in allowed_set:
                excluded_unreviewed.append(f"owner_host/{rel_f}")

with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
    if src_dir.exists() and not src_dir.is_symlink():
        for rel in ALLOWED_OWNER_FILES:
            ok, reason = is_safe_regular_file(src_dir, rel)
            if not ok:
                if reason == "missing":
                    missing_expected.append(rel)
                else:
                    rejected_entries.append({"path": f"owner_host/{rel}", "reason": reason})
                    missing_expected.append(rel)
                continue
            raw_bytes = (src_dir / rel).read_bytes()
            redacted = redact_text(raw_bytes.decode("utf-8", errors="replace")).encode("utf-8")
            arcname = f"owner_host/{rel}"
            zf.writestr(arcname, redacted)
            exported_files[arcname] = hashlib.sha256(redacted).hexdigest()
    else:
        missing_expected.extend(ALLOWED_OWNER_FILES)

    # Allowlisted sanitized launcher logs only under playwright_artifacts (never screenshots, traces, DBs)
    if art_dir.exists() and not art_dir.is_symlink():
        for dp, dns, fns in os.walk(art_dir, followlinks=False):
            dp_path = Path(dp)
            kept = []
            for d in sorted(dns):
                full_d = dp_path / d
                rel_d = full_d.relative_to(art_dir).as_posix()
                if full_d.is_symlink():
                    rejected_entries.append({"path": f"playwright_artifacts/{rel_d}", "reason": "symlink_dir_rejected"})
                else:
                    kept.append(d)
            dns[:] = kept
            for fn in sorted(fns):
                full_f = dp_path / fn
                rel_f = full_f.relative_to(art_dir).as_posix()
                if full_f.is_symlink():
                    rejected_entries.append({"path": f"playwright_artifacts/{rel_f}", "reason": "symlink_file_rejected"})
                    continue
                if fn != "managed_launcher_sanitized.log":
                    excluded_unreviewed.append(f"playwright_artifacts/{rel_f}")
                    continue
                ok, reason = is_safe_regular_file(art_dir, rel_f)
                if not ok:
                    rejected_entries.append({"path": f"playwright_artifacts/{rel_f}", "reason": reason})
                    continue
                redacted = redact_text(full_f.read_text(encoding="utf-8", errors="replace")).encode("utf-8")
                arcname = f"playwright_artifacts/{rel_f}"
                zf.writestr(arcname, redacted)
                exported_files[arcname] = hashlib.sha256(redacted).hexdigest()

    missing_profile_files = [p for p in REQUIRED_PROFILE_FILES if f"owner_host/{p}" not in exported_files]
    run_summary_verdict = "UNKNOWN"
    run_summary_path = src_dir / "RUN_SUMMARY.json"
    if run_summary_path.is_file() and not run_summary_path.is_symlink():
        try:
            run_summary_verdict = str(json.loads(run_summary_path.read_text(encoding="utf-8")).get("verdict", "UNKNOWN"))
        except Exception:
            run_summary_verdict = "UNREADABLE"

    export_complete_for_acceptance = (
        len(missing_profile_files) == 0
        and run_summary_verdict == "PASS"
        and "owner_host/DIST_REACT_ASSET_HASHES.json" in exported_files
        and "owner_host/manifest_post.json" in exported_files
    )

    manifest = {
        "schemaVersion": "v0.9.0",
        "candidateVersion": "v0.9.0",
        "candidateManifestSha256": candidate_manifest_sha,
        "executionAttemptId": execution_attempt_id,
        "exportedAtUtc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "note": "Successful evidence export does NOT imply successful application acceptance.",
        "runSummaryVerdict": run_summary_verdict,
        "allEightProfileFilesPresent": len(missing_profile_files) == 0,
        "missingProfileFiles": missing_profile_files,
        "missingOptionalOrExpectedFiles": missing_expected,
        "rejectedEntries": rejected_entries,
        "excludedUnreviewedCount": len(excluded_unreviewed),
        "exportedFileCount": len(exported_files),
        "exportedFilesSha256": exported_files,
        "evidenceCompleteForAcceptanceReview": export_complete_for_acceptance,
    }
    zf.writestr("EXPORT_MANIFEST.json", (json.dumps(manifest, indent=2) + "\n").encode("utf-8"))

print(
    f"Exported {len(exported_files)} allowlisted redacted evidence files -> {out_zip} "
    f"(profile_files={8 - len(missing_profile_files)}/8, missing_profile={len(missing_profile_files)}, "
    f"rejected={len(rejected_entries)}, excluded_unreviewed={len(excluded_unreviewed)}, "
    f"run_verdict={run_summary_verdict})"
)
EOF
