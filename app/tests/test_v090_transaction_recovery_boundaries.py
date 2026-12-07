#!/usr/bin/env python3
"""VithaiGuard v0.9.0 — Transaction Recovery Across Server Restart, Port Change, Restore & Rejection Boundaries."""

from __future__ import annotations

import json
import re
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from http.cookiejar import CookieJar
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def alloc_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def start_launcher(data_dir: Path, port: int) -> tuple[subprocess.Popen, str, str]:
    log_path = data_dir / f"launcher_{port}.log"
    log_fh = log_path.open("w", encoding="utf-8")
    proc = subprocess.Popen(
        [
            sys.executable,
            "-u",
            str(ROOT / "launcher" / "start_local.py"),
            "--data-dir",
            str(data_dir),
            "--demo-profile",
            "default",
            "--port",
            str(port),
        ],
        cwd=str(ROOT),
        stdout=log_fh,
        stderr=subprocess.STDOUT,
    )
    base_url = ""
    token = ""
    t0 = time.time()
    while time.time() - t0 < 15:
        if log_path.exists():
            txt = log_path.read_text(encoding="utf-8", errors="replace")
            m_url = re.search(r"http://127\.0\.0\.1:(\d+)", txt)
            if m_url and int(m_url.group(1)) > 0:
                base_url = m_url.group(0)
            m_tok = re.search(r"Launcher\s+token\s*:\s*([A-Za-z0-9._~+/=-]+)", txt, re.I)
            if m_tok:
                token = m_tok.group(1)
            if base_url and token:
                break
        if proc.poll() is not None:
            break
        time.sleep(0.1)
    log_fh.close()
    if not base_url or not token:
        proc.kill()
        proc.wait(timeout=5)
        log_dump = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""
        raise RuntimeError(f"Failed to start launcher and capture base_url/token. Log:\n{log_dump}")

    # Wait for /v1/health
    for _ in range(40):
        try:
            with urllib.request.urlopen(f"{base_url}/v1/health", timeout=5) as r:
                if r.status == 200:
                    break
        except Exception:
            time.sleep(0.15)
    return proc, base_url, token


def stop_launcher(proc: subprocess.Popen) -> None:
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=5)


def make_opener() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))


def api_json(
    opener: urllib.request.OpenerDirector,
    method: str,
    url: str,
    payload: dict | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    if payload is not None:
        req.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    try:
        with opener.open(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        body = err.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(body)
        except Exception:
            parsed = {"raw": body}
        return err.code, parsed


class TestTransactionRecoveryBoundaries(unittest.TestCase):
    def test_restart_changed_port_restore_epoch_and_rejection_distinction(self) -> None:
        with tempfile.TemporaryDirectory(prefix="vg_tx_boundary_") as td:
            data_dir = Path(td)
            port1 = alloc_port()
            proc1, base1, tok1 = start_launcher(data_dir, port1)
            try:
                op1 = make_opener()
                st, ex = api_json(op1, "POST", f"{base1}/v1/auth/exchange", {"launcherToken": tok1})
                self.assertEqual(st, 200, ex)
                csrf1 = ex["csrfToken"]
                st, bs1 = api_json(
                    op1, "POST", f"{base1}/v1/auth/bootstrap-credentials",
                    {"coordinatorCredential": "coord-pass-1234", "adminCredential": "admin-pass-1234"},
                    {"X-VG-CSRF": csrf1},
                )
                self.assertEqual(st, 201, bs1)
                st, ul1 = api_json(
                    op1, "POST", f"{base1}/v1/auth/unlock",
                    {"role": "administrator", "credential": "admin-pass-1234"},
                    {"X-VG-CSRF": csrf1},
                )
                self.assertEqual(st, 200, ul1)

                st, h1 = api_json(op1, "GET", f"{base1}/v1/health")
                self.assertEqual(st, 200)
                epoch1 = h1["workspaceEpoch"]

                st, snap1 = api_json(op1, "GET", f"{base1}/v1/snapshot")
                self.assertEqual(st, 200)
                season_id = snap1["seasons"][0]["season_id"]
                lot_id = snap1["lots"][0]["lot_id"]
                orig_rev = snap1["bank"]["global_revision"]
                orig_mass = snap1["lots"][0]["physical_mass_grams"]

                # 1. Backup baseline before transactions
                st, bk = api_json(
                    op1,
                    "POST",
                    f"{base1}/v1/recovery/backup",
                    {"label": "pre-tx-boundary"},
                    {"X-VG-CSRF": csrf1},
                )
                self.assertEqual(st, 201, bk)

                # 2. Definitive initial rejection (invalid payload: deltaGrams=0 -> 422)
                # Zero DB effect; safe to distinguish from ambiguous dispatch
                definitive_key = "vg-adj-definitive-reject-001"
                st, rej = api_json(
                    op1,
                    "POST",
                    f"{base1}/v1/adjustments",
                    {
                        "seasonId": season_id,
                        "lotId": lot_id,
                        "eventKind": "PHYSICAL_LOSS",
                        "deltaGrams": 0,
                        "reasonText": "Zero gram invalid check",
                    },
                    {"X-VG-CSRF": csrf1, "Idempotency-Key": definitive_key},
                )
                self.assertEqual(st, 400, rej)
                st, snap_after_rej = api_json(op1, "GET", f"{base1}/v1/snapshot")
                self.assertEqual(snap_after_rej["bank"]["global_revision"], orig_rev)
                self.assertEqual(snap_after_rej["lots"][0]["physical_mass_grams"], orig_mass)

                # 3. Genuine commit (simulating committed-but-response-lost before client saw receipt)
                logical_key = "vg-adj-durable-restart-001"
                valid_payload = {
                    "seasonId": season_id,
                    "lotId": lot_id,
                    "eventKind": "PHYSICAL_LOSS",
                    "deltaGrams": -25,
                    "reasonText": "Durable boundary recovery test",
                }
                st, receipt1 = api_json(
                    op1,
                    "POST",
                    f"{base1}/v1/adjustments",
                    valid_payload,
                    {"X-VG-CSRF": csrf1, "Idempotency-Key": logical_key},
                )
                self.assertEqual(st, 201, receipt1)

                # 4. Subsequent HTTP 409 mismatch after committed dispatch MUST NOT invalidate original receipt
                bad_payload = dict(valid_payload, deltaGrams=-50)
                st, conflict = api_json(
                    op1,
                    "POST",
                    f"{base1}/v1/adjustments",
                    bad_payload,
                    {"X-VG-CSRF": csrf1, "Idempotency-Key": logical_key},
                )
                self.assertEqual(st, 409, conflict)
                err_code = conflict.get("detail", {}).get("errorCode") if isinstance(conflict.get("detail"), dict) else (conflict.get("errorCode") or conflict.get("code"))
                self.assertEqual(err_code, "IDEMPOTENCY_CONFLICT")
            finally:
                stop_launcher(proc1)

            # 5. Restart server on a DIFFERENT localhost port & re-authenticate (new session/CSRF)
            port2 = alloc_port()
            while port2 == port1:
                port2 = alloc_port()
            proc2, base2, tok2 = start_launcher(data_dir, port2)
            try:
                op2 = make_opener()
                st, ex2 = api_json(op2, "POST", f"{base2}/v1/auth/exchange", {"launcherToken": tok2})
                self.assertEqual(st, 200, ex2)
                csrf2 = ex2["csrfToken"]
                st, bs2 = api_json(
                    op2, "POST", f"{base2}/v1/auth/bootstrap-credentials",
                    {"coordinatorCredential": "coord-pass-1234", "adminCredential": "admin-pass-1234"},
                    {"X-VG-CSRF": csrf2},
                )
                self.assertEqual(st, 201, bs2)
                st, ul2 = api_json(
                    op2, "POST", f"{base2}/v1/auth/unlock",
                    {"role": "administrator", "credential": "admin-pass-1234"},
                    {"X-VG-CSRF": csrf2},
                )
                self.assertEqual(st, 200, ul2)

                # Replay exact original Idempotency-Key + payload after restart & port change
                st, replay = api_json(
                    op2,
                    "POST",
                    f"{base2}/v1/adjustments",
                    valid_payload,
                    {"X-VG-CSRF": csrf2, "Idempotency-Key": logical_key},
                )
                self.assertEqual(st, 200, replay)
                self.assertEqual(replay, receipt1, "Replay after restart/port change must return exact original receipt")

                # Verify zero duplicate committed effects
                st, snap2 = api_json(op2, "GET", f"{base2}/v1/snapshot")
                self.assertEqual(snap2["lots"][0]["physical_mass_grams"], orig_mass - 25)
                self.assertEqual(snap2["bank"]["global_revision"], orig_rev + 1)

                # 6. Same-bank database restoration MUST advance workspaceEpoch so pre-restore scopes are isolated
                st, rest = api_json(
                    op2,
                    "POST",
                    f"{base2}/v1/recovery/restore",
                    {
                        "backupPath": bk["backupPath"],
                        "expectedSha256": bk["sha256"],
                        "confirmOverwriteLiveDb": True,
                    },
                    {"X-VG-CSRF": csrf2},
                )
                self.assertEqual(st, 200, rest)
                st, h2 = api_json(op2, "GET", f"{base2}/v1/health")
                self.assertEqual(st, 200)
                self.assertNotEqual(h2["workspaceEpoch"], epoch1, "workspaceEpoch must change after same-bank restore")
            finally:
                stop_launcher(proc2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
