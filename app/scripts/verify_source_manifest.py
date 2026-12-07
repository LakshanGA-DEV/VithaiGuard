#!/usr/bin/env python3
"""Portable VithaiGuard source manifest verifier (macOS, Linux, Windows).

Replaces GNU-specific `sha256sum` with a pure-Python verifier that:
- Verifies 100% of SHA256SUMS.txt entries (exact SHA-256 match).
- Verifies immutable manifest identity when --expected-manifest-sha256 is supplied.
- Detects missing files, modified source files, altered manifests, and unexpected
  untracked files outside explicitly approved generated-output paths.
- Rejects symlinks and path traversal (`..`).
- Handles paths containing spaces and Unicode/Tamil characters cleanly.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any

APPROVED_GENERATED_PREFIXES = (
    "frontend/node_modules/",
    "frontend/dist_react/",
    "frontend/test-results/",
    "frontend/playwright-report/",
    "evidence/owner_host/",
    "evidence/playwright_artifacts/",
    ".pytest_cache/",
)

APPROVED_GENERATED_EXACT = {
    "evidence/VithaiGuard_v0.9.3_Owner_Host_Evidence_Sanitized.zip",
    # Output left behind by owner-host runs of earlier releases.
    "evidence/VithaiGuard_v0.9.2_Owner_Host_Evidence_Sanitized.zip",
    "evidence/VithaiGuard_v0.9.1_Owner_Host_Evidence_Sanitized.zip",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def is_approved_generated(rel_posix: str) -> bool:
    if rel_posix in APPROVED_GENERATED_EXACT:
        return True
    for prefix in APPROVED_GENERATED_PREFIXES:
        if rel_posix.startswith(prefix):
            return True
    parts = rel_posix.split("/")
    if "__pycache__" in parts or rel_posix.endswith(".pyc") or rel_posix.endswith(".DS_Store"):
        return True
    return False


def parse_manifest(manifest_path: Path) -> tuple[dict[str, str], list[str]]:
    entries: dict[str, str] = {}
    errors: list[str] = []
    raw_lines = manifest_path.read_text(encoding="utf-8").splitlines()
    for idx, line in enumerate(raw_lines, start=1):
        if not line.strip():
            continue
        if "  " not in line:
            errors.append(f"Malformed manifest line {idx}: missing two-space separator")
            continue
        digest, rel = line.split("  ", 1)
        digest = digest.strip().lower()
        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            errors.append(f"Malformed SHA-256 on line {idx}: {digest!r}")
            continue
        if rel.startswith("/") or rel.startswith("\\") or ".." in Path(rel).parts:
            errors.append(f"Unsafe path in manifest line {idx}: {rel!r}")
            continue
        if rel in entries:
            errors.append(f"Duplicate manifest entry on line {idx}: {rel!r}")
            continue
        entries[rel] = digest
    return entries, errors


def verify_manifest(
    root: Path,
    manifest_rel: str = "SHA256SUMS.txt",
    expected_manifest_sha256: str | None = None,
    allow_generated: bool = False,
) -> dict[str, Any]:
    root = root.resolve()
    manifest_path = root / manifest_rel
    result: dict[str, Any] = {
        "root": str(root),
        "manifest": manifest_rel,
        "manifest_sha256": None,
        "expected_manifest_sha256": expected_manifest_sha256,
        "allow_generated": allow_generated,
        "manifest_entries": 0,
        "verified_entries": 0,
        "missing_files": [],
        "mismatched_files": [],
        "symlink_rejections": [],
        "unexpected_files": [],
        "approved_generated_files_count": 0,
        "parse_errors": [],
        "status": "FAIL",
    }

    if not manifest_path.exists() or manifest_path.is_symlink() or not manifest_path.is_file():
        result["parse_errors"].append(f"Manifest missing or not a regular file: {manifest_rel}")
        return result

    actual_manifest_sha = sha256_file(manifest_path)
    result["manifest_sha256"] = actual_manifest_sha
    if expected_manifest_sha256 and actual_manifest_sha != expected_manifest_sha256.lower():
        result["parse_errors"].append(
            f"Manifest SHA-256 mismatch: expected={expected_manifest_sha256.lower()} actual={actual_manifest_sha}"
        )
        return result

    entries, parse_errors = parse_manifest(manifest_path)
    result["parse_errors"].extend(parse_errors)
    result["manifest_entries"] = len(entries)
    if parse_errors or not entries:
        if not entries:
            result["parse_errors"].append("Manifest contains zero entries")
        return result

    # Verify every manifest entry
    for rel, expected_digest in sorted(entries.items()):
        target = root / rel
        # Check for symlink along any component from root to target
        cur = root
        is_sym = False
        for part in Path(rel).parts:
            cur = cur / part
            if cur.is_symlink():
                is_sym = True
                break
        if is_sym:
            result["symlink_rejections"].append(rel)
            continue
        if not target.exists() or not target.is_file():
            result["missing_files"].append(rel)
            continue
        try:
            target.resolve().relative_to(root)
        except ValueError:
            result["symlink_rejections"].append(rel)
            continue
        actual_digest = sha256_file(target)
        if actual_digest != expected_digest:
            result["mismatched_files"].append(
                {"path": rel, "expected": expected_digest, "actual": actual_digest}
            )
        else:
            result["verified_entries"] += 1

    # Walk directory tree to detect unexpected files or symlinks
    approved_count = 0
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dp = Path(dirpath)
        # Check directory symlinks and prune approved generated dirs for speed
        kept_dirs = []
        for d in sorted(dirnames):
            full_d = dp / d
            rel_d = full_d.relative_to(root).as_posix()
            if full_d.is_symlink():
                if allow_generated and is_approved_generated(rel_d + "/"):
                    approved_count += 1
                else:
                    result["symlink_rejections"].append(rel_d)
                continue
            if allow_generated and is_approved_generated(rel_d + "/"):
                approved_count += 1
                continue
            kept_dirs.append(d)
        dirnames[:] = kept_dirs

        for fn in sorted(filenames):
            full_f = dp / fn
            rel_f = full_f.relative_to(root).as_posix()
            if rel_f == manifest_rel:
                continue
            if full_f.is_symlink():
                if allow_generated and is_approved_generated(rel_f):
                    approved_count += 1
                else:
                    result["symlink_rejections"].append(rel_f)
                continue
            if rel_f in entries:
                continue
            if allow_generated and is_approved_generated(rel_f):
                approved_count += 1
                continue
            result["unexpected_files"].append(rel_f)

    result["approved_generated_files_count"] = approved_count

    ok = (
        not result["parse_errors"]
        and not result["missing_files"]
        and not result["mismatched_files"]
        and not result["symlink_rejections"]
        and not result["unexpected_files"]
        and result["verified_entries"] == result["manifest_entries"]
    )
    result["status"] = "PASS" if ok else "FAIL"
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Portable VithaiGuard source manifest verifier.")
    parser.add_argument("--root", default=".", help="Candidate root directory")
    parser.add_argument("--manifest", default="SHA256SUMS.txt", help="Manifest path relative to root")
    parser.add_argument("--expected-manifest-sha256", default=None, help="Expected SHA-256 of SHA256SUMS.txt")
    parser.add_argument(
        "--allow-generated",
        action="store_true",
        help="Allow approved generated outputs (node_modules, dist_react, evidence/owner_host, __pycache__)",
    )
    parser.add_argument("--out", default=None, help="Optional JSON report output path")
    args = parser.parse_args(argv)

    res = verify_manifest(
        root=Path(args.root),
        manifest_rel=args.manifest,
        expected_manifest_sha256=args.expected_manifest_sha256,
        allow_generated=args.allow_generated,
    )

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    summary = (
        f"MANIFEST_{res['status']}: {res['verified_entries']}/{res['manifest_entries']} verified "
        f"(missing={len(res['missing_files'])}, mismatched={len(res['mismatched_files'])}, "
        f"symlinks={len(res['symlink_rejections'])}, unexpected={len(res['unexpected_files'])}, "
        f"manifest_sha256={res['manifest_sha256']})"
    )
    print(summary)
    if res["status"] != "PASS":
        for key in ("parse_errors", "missing_files", "mismatched_files", "symlink_rejections", "unexpected_files"):
            if res[key]:
                print(f"  {key}: {res[key][:10]}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
