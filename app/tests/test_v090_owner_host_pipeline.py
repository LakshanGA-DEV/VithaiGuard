#!/usr/bin/env python3
"""VithaiGuard v0.9.0 — Owner-Host Pipeline, Portable Manifest Verifier & Sanitized Exporter Controls."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERIFIER = ROOT / "scripts" / "verify_source_manifest.py"
EXPORTER = ROOT / "scripts" / "export_sanitized_evidence.sh"
OWNER_SCRIPT = ROOT / "scripts" / "owner_host_frontend_verify.sh"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class TestPortableManifestVerifier(unittest.TestCase):
    def _build_fixture(self, base: Path) -> str:
        (base / "src").mkdir(parents=True)
        (base / "src" / "normal.txt").write_text("hello vithaiguard\n", encoding="utf-8")
        # Path with spaces and Tamil Unicode characters
        tamil_dir = base / "சோதனை விதை" / "sub folder"
        tamil_dir.mkdir(parents=True)
        (tamil_dir / "விதை அட்டவணை 01.txt").write_text("நெல் விதை\n", encoding="utf-8")

        files = sorted(
            p.relative_to(base).as_posix()
            for p in base.rglob("*")
            if p.is_file() and p.name != "SHA256SUMS.txt"
        )
        lines = [f"{sha256_bytes((base / rel).read_bytes())}  {rel}" for rel in files]
        manifest_bytes = ("\n".join(lines) + "\n").encode("utf-8")
        (base / "SHA256SUMS.txt").write_bytes(manifest_bytes)
        return sha256_bytes(manifest_bytes)

    def test_01_spaces_and_tamil_paths_pass(self) -> None:
        with tempfile.TemporaryDirectory(prefix="vg_manifest_ok_") as td:
            base = Path(td)
            msha = self._build_fixture(base)
            out_json = base / "out.json"
            r = subprocess.run(
                [sys.executable, str(VERIFIER), "--root", str(base), "--expected-manifest-sha256", msha, "--out", str(out_json)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            data = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(data["status"], "PASS")
            self.assertEqual(data["verified_entries"], 2)

    def test_02_approved_generated_outputs_allowed_only_with_flag(self) -> None:
        with tempfile.TemporaryDirectory(prefix="vg_manifest_gen_") as td:
            base = Path(td)
            msha = self._build_fixture(base)
            (base / "frontend" / "dist_react").mkdir(parents=True)
            (base / "frontend" / "dist_react" / "index.html").write_text("<html></html>", encoding="utf-8")
            (base / "evidence" / "owner_host").mkdir(parents=True)
            (base / "evidence" / "owner_host" / "preflight.log").write_text("ok\n", encoding="utf-8")

            # Strict mode rejects untracked generated files
            r_strict = subprocess.run(
                [sys.executable, str(VERIFIER), "--root", str(base), "--expected-manifest-sha256", msha],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(r_strict.returncode, 0)

            # --allow-generated accepts approved generated outputs
            r_allow = subprocess.run(
                [sys.executable, str(VERIFIER), "--root", str(base), "--expected-manifest-sha256", msha, "--allow-generated"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(r_allow.returncode, 0, r_allow.stdout + r_allow.stderr)

    def test_03_unexpected_source_file_modified_source_and_tampered_manifest_rejected(self) -> None:
        with tempfile.TemporaryDirectory(prefix="vg_manifest_neg_") as td:
            base = Path(td)
            msha = self._build_fixture(base)

            # Unexpected untracked source file
            extra = base / "src" / "sneaky.py"
            extra.write_text("x = 1\n", encoding="utf-8")
            r1 = subprocess.run(
                [sys.executable, str(VERIFIER), "--root", str(base), "--expected-manifest-sha256", msha, "--allow-generated"],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(r1.returncode, 0)
            extra.unlink()

            # Modified source file
            (base / "src" / "normal.txt").write_text("tampered\n", encoding="utf-8")
            r2 = subprocess.run(
                [sys.executable, str(VERIFIER), "--root", str(base), "--expected-manifest-sha256", msha, "--allow-generated"],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(r2.returncode, 0)

            # Tampered manifest even if hashes internally match
            (base / "src" / "normal.txt").write_text("hello vithaiguard\n", encoding="utf-8")
            (base / "SHA256SUMS.txt").write_text(
                (base / "SHA256SUMS.txt").read_text(encoding="utf-8") + "\n",
                encoding="utf-8",
            )
            r3 = subprocess.run(
                [sys.executable, str(VERIFIER), "--root", str(base), "--expected-manifest-sha256", msha],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(r3.returncode, 0)

    def test_04_symlink_rejected(self) -> None:
        with tempfile.TemporaryDirectory(prefix="vg_manifest_sym_") as td:
            base = Path(td)
            msha = self._build_fixture(base)
            os.symlink("/etc/hosts", base / "src" / "link.txt")
            r = subprocess.run(
                [sys.executable, str(VERIFIER), "--root", str(base), "--expected-manifest-sha256", msha, "--allow-generated"],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(r.returncode, 0)


class TestSanitizedEvidenceExporter(unittest.TestCase):
    def test_05_all_eight_profile_files_redaction_exclusions_and_symlink_rejection(self) -> None:
        with tempfile.TemporaryDirectory(prefix="vg_export_test_") as td:
            tmp = Path(td)
            src = tmp / "owner_host"
            art = tmp / "playwright_artifacts"
            out_zip = tmp / "sanitized.zip"

            for prof in ("default", "m1_nonpacket_demo"):
                pdir = src / "profiles" / prof
                pdir.mkdir(parents=True)
                (pdir / "discovery.json").write_text('{"suites": []}\n', encoding="utf-8")
                (pdir / "report.json").write_text('{"stats": {"expected": 12}}\n', encoding="utf-8")
                (pdir / "reconciliation.json").write_text('{"profile": "' + prof + '"}\n', encoding="utf-8")
                (pdir / "e2e.log").write_text(
                    "Launcher token: SECRET_LAUNCH_TOKEN_999\n"
                    "X-VG-CSRF: SECRET_CSRF_ABC123\n"
                    "Cookie: vg_session=SECRET_COOKIE_XYZ\n"
                    '{"csrfToken": "SECRET_JSON_CSRF", "credential": "SECRET_PASS_123"}\n',
                    encoding="utf-8",
                )

            (src / "preflight.log").write_text("node_version=v20.18.0\n", encoding="utf-8")
            (src / "RUN_SUMMARY.json").write_text('{"verdict": "PASS"}\n', encoding="utf-8")
            (src / "DIST_REACT_ASSET_HASHES.json").write_text('{"asset_count": 3}\n', encoding="utf-8")
            (src / "manifest_post.json").write_text('{"status": "PASS"}\n', encoding="utf-8")

            # Unreviewed / sensitive / binary files that MUST be excluded
            (src / "seedbank.sqlite3").write_bytes(b"SQLite format 3\x00dummy")
            (src / "unreviewed_notes.txt").write_text("do not export\n", encoding="utf-8")
            (src / "screenshot.png").write_bytes(b"\x89PNG\r\n\x1a\n")
            (src / "trace.zip").write_bytes(b"PK\x03\x04dummy")
            # Symlink that MUST be rejected
            os.symlink("/etc/hosts", src / "npm_ci.log")

            # Artifacts dir: sanitized log allowed, PNG/DB excluded
            (art / "run1").mkdir(parents=True)
            (art / "run1" / "managed_launcher_sanitized.log").write_text("Launcher token: TOK_ART_777\n", encoding="utf-8")
            (art / "run1" / "fail_shot.png").write_bytes(b"\x89PNG\r\n\x1a\n")

            r = subprocess.run(
                [
                    "bash",
                    str(EXPORTER),
                    str(src),
                    str(out_zip),
                    str(art),
                    "a" * 64,
                    "attempt-test-001",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue(out_zip.is_file())

            with zipfile.ZipFile(out_zip, "r") as zf:
                names = set(zf.namelist())
                # All 8 profile files MUST be present
                for prof in ("default", "m1_nonpacket_demo"):
                    for fn in ("discovery.json", "report.json", "reconciliation.json", "e2e.log"):
                        self.assertIn(f"owner_host/profiles/{prof}/{fn}", names)
                # Forbidden files MUST be absent
                for forbidden in (
                    "owner_host/seedbank.sqlite3",
                    "owner_host/unreviewed_notes.txt",
                    "owner_host/screenshot.png",
                    "owner_host/trace.zip",
                    "owner_host/npm_ci.log",
                    "playwright_artifacts/run1/fail_shot.png",
                ):
                    self.assertNotIn(forbidden, names)
                # Allowed sanitized artifact log present & redacted
                art_txt = zf.read("playwright_artifacts/run1/managed_launcher_sanitized.log").decode("utf-8")
                self.assertNotIn("TOK_ART_777", art_txt)
                self.assertIn("[REDACTED]", art_txt)
                # Secrets redacted in e2e.log
                e2e_txt = zf.read("owner_host/profiles/default/e2e.log").decode("utf-8")
                for secret in ("SECRET_LAUNCH_TOKEN_999", "SECRET_CSRF_ABC123", "SECRET_COOKIE_XYZ", "SECRET_JSON_CSRF", "SECRET_PASS_123"):
                    self.assertNotIn(secret, e2e_txt)
                # EXPORT_MANIFEST.json binds candidate & attempt & records symlink rejection
                manifest = json.loads(zf.read("EXPORT_MANIFEST.json").decode("utf-8"))
                self.assertEqual(manifest["candidateManifestSha256"], "a" * 64)
                self.assertEqual(manifest["executionAttemptId"], "attempt-test-001")
                self.assertTrue(manifest["allEightProfileFilesPresent"])
                self.assertEqual(manifest["missingProfileFiles"], [])
                self.assertTrue(any("npm_ci.log" in x["path"] for x in manifest["rejectedEntries"]))
                self.assertTrue(manifest["evidenceCompleteForAcceptanceReview"])

    def test_06_partial_or_failed_run_never_marked_complete_acceptance(self) -> None:
        with tempfile.TemporaryDirectory(prefix="vg_export_partial_") as td:
            tmp = Path(td)
            src = tmp / "owner_host"
            src.mkdir(parents=True)
            out_zip = tmp / "partial.zip"
            (src / "preflight.log").write_text("FAIL_PREFLIGHT: Node v18 < 20\n", encoding="utf-8")
            (src / "RUN_SUMMARY.json").write_text('{"verdict": "BLOCKED_PREFLIGHT", "exitCode": 2}\n', encoding="utf-8")

            r = subprocess.run(
                ["bash", str(EXPORTER), str(src), str(out_zip), str(tmp / "no_art"), "b" * 64, "attempt-partial-002"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            with zipfile.ZipFile(out_zip, "r") as zf:
                manifest = json.loads(zf.read("EXPORT_MANIFEST.json").decode("utf-8"))
                self.assertFalse(manifest["allEightProfileFilesPresent"])
                self.assertEqual(len(manifest["missingProfileFiles"]), 8)
                self.assertFalse(manifest["evidenceCompleteForAcceptanceReview"])
                self.assertEqual(manifest["runSummaryVerdict"], "BLOCKED_PREFLIGHT")

    def test_07_owner_script_has_zero_gnu_sha256sum_dependency(self) -> None:
        txt = OWNER_SCRIPT.read_text(encoding="utf-8")
        # Must not invoke GNU sha256sum command anywhere (comments excepted)
        code_lines = [ln for ln in txt.splitlines() if not ln.lstrip().startswith("#")]
        self.assertFalse(any("sha256sum" in ln for ln in code_lines), "owner_host_frontend_verify.sh must not invoke GNU sha256sum")


if __name__ == "__main__":
    unittest.main(verbosity=2)
