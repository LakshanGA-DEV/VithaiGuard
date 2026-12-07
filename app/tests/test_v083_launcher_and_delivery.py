"""VithaiGuard v0.8.3 — Real CLI Subprocess Launcher & Delivery Lifecycle Suite (WS5).

Executes 9 real subprocess lifecycle checks against `launcher/start_local.py`:
  CLI-01: `--demo-profile default` launches, reports default/packet enforcement, M1 returns 422.
  CLI-02: `--demo-profile m1-nonpacket-demo` launches, reports non-packet compatible, M1 returns 201.
  CLI-03: Fresh isolated `--data-dir` creates DB + backups inside that dir without touching `local_data/`.
  CLI-04: Reopening an existing compatible DB in `--data-dir` succeeds with persisted records intact.
  CLI-05: Incompatible `--demo-profile` against existing DB exits 2 with DEMO_PROFILE_DB_MISMATCH and zero DB mutation.
  CLI-06: Occupied-port fallback automatically binds to next free loopback port.
  CLI-07: Graceful SIGTERM shutdown exits cleanly with return code 0.
  CLI-08: Restart persistence & session invalidation (old session rejected 401, credentialsConfigured=False, DB persisted).
  CLI-09: Relocated source directory execution + live M2/M4 worker call succeeds.
"""
from __future__ import annotations

import hashlib
import os
import json
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LAUNCHER = ROOT / "launcher" / "start_local.py"
EVIDENCE_PATH = ROOT / "evidence" / "V083_CLI_LAUNCHER_DELIVERY.json"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _http_json(
    url: str,
    method: str = "GET",
    payload: dict | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict, dict[str, str]]:
    req_headers = {"Accept": "application/json"}
    if headers:
        req_headers.update(headers)
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        req_headers.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = resp.read().decode("utf-8")
            return resp.status, (json.loads(body) if body else {}), dict(resp.headers.items())
    except urllib.error.HTTPError as err:
        body = err.read().decode("utf-8")
        try:
            parsed = json.loads(body) if body else {}
        except json.JSONDecodeError:
            parsed = {"raw": body}
        return err.code, parsed, dict(err.headers.items())


def _extract_cookie(headers: dict[str, str]) -> str:
    for k, v in headers.items():
        if k.lower() == "set-cookie":
            return v.split(";", 1)[0]
    raise AssertionError(f"Missing Set-Cookie header in {headers}")


def _start_launcher(
    launcher_script: Path,
    args: list[str],
    cwd: Path | None = None,
    timeout: float = 20.0,
) -> tuple[subprocess.Popen, str, int, str]:
    log_fd, log_name = tempfile.mkstemp(prefix="vg_launcher_", suffix=".log")
    log_path = Path(log_name)
    log_file = os.fdopen(log_fd, "w+", encoding="utf-8")
    proc = subprocess.Popen(
        [sys.executable, "-u", str(launcher_script), *args],
        cwd=str(cwd or launcher_script.parent.parent),
        stdout=log_file,
        stderr=subprocess.STDOUT,
        text=True,
    )
    proc._vg_log_file = log_file  # type: ignore[attr-defined]
    proc._vg_log_path = log_path  # type: ignore[attr-defined]
    deadline = time.monotonic() + timeout
    port: int | None = None
    token: str | None = None
    while time.monotonic() < deadline:
        content = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""
        if port is None:
            m_url = re.search(r"http://127\.0\.0\.1:(\d+)", content)
            if m_url:
                port = int(m_url.group(1))
        if token is None:
            m_tok = re.search(r"Launcher Token\s*:\s*([^\s]+)", content)
            if m_tok:
                token = m_tok.group(1)
        if port is not None and token is not None:
            base = f"http://127.0.0.1:{port}"
            try:
                status, _, _ = _http_json(f"{base}/v1/health")
                if status == 200:
                    return proc, base, port, token
            except Exception:
                pass
        if proc.poll() is not None:
            final_log = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""
            _stop_launcher(proc)
            raise RuntimeError(f"Launcher exited early with rc={proc.returncode}\nLOG:\n{final_log}")
        time.sleep(0.08)
    final_log = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""
    _stop_launcher(proc)
    raise RuntimeError(f"Timed out waiting for launcher.\nLOG:\n{final_log}")


def _stop_launcher(proc: subprocess.Popen, timeout: float = 15.0) -> int:
    if proc.poll() is None:
        proc.send_signal(signal.SIGTERM)
        try:
            rc = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            rc = proc.wait(timeout=5)
    else:
        rc = proc.returncode
    lf = getattr(proc, "_vg_log_file", None)
    if lf is not None:
        try:
            lf.close()
        except Exception:
            pass
    lp = getattr(proc, "_vg_log_path", None)
    if lp is not None:
        try:
            lp.unlink(missing_ok=True)
        except Exception:
            pass
    return int(rc)


def _auth_session(base: str, token: str, password: str = "CliTestAdmin#2026") -> tuple[str, str]:
    status, body, headers = _http_json(
        f"{base}/v1/auth/exchange",
        method="POST",
        payload={"launcherToken": token},
        headers={"Origin": base},
    )
    assert status == 200, f"Session exchange failed: {status} {body}"
    cookie = _extract_cookie(headers)
    csrf = body["csrfToken"]

    status, body, _ = _http_json(
        f"{base}/v1/auth/bootstrap-credentials",
        method="POST",
        payload={"coordinatorCredential": "CliTestCoord#2026", "adminCredential": password},
        headers={"Origin": base, "Cookie": cookie, "X-VG-CSRF": csrf},
    )
    assert status == 201, f"Bootstrap failed: {status} {body}"

    status, body, _ = _http_json(
        f"{base}/v1/auth/unlock",
        method="POST",
        payload={"role": "administrator", "credential": password},
        headers={"Origin": base, "Cookie": cookie, "X-VG-CSRF": csrf},
    )
    assert status == 200, f"Unlock failed: {status} {body}"
    return cookie, csrf


def _first_variety_and_season(base: str, cookie: str) -> tuple[str, str]:
    st, snap, _ = _http_json(f"{base}/v1/snapshot", headers={"Cookie": cookie})
    assert st == 200, f"Snapshot failed: {st} {snap}"
    varieties = snap.get("varieties", [])
    seasons = snap.get("seasons", [])
    variety_id = varieties[0]["variety_id"] if varieties else "VAR-001"
    season_id = seasons[0]["season_id"] if seasons else "2026-KHARIF"
    return variety_id, season_id


def _sim_payload(season_id: str, variety_id: str) -> dict:
    return {
        "seasonId": season_id,
        "varietyId": variety_id,
        "openingReceiptsInTransit": False,
        "scenario": {
            "scenarioVersion": "LAB-DEVELOPMENT-ONLY",
            "randomSeed": 319,
            "numPaths": 60,
            "targetHalfWidth": 0.2,
            "horizonSeasons": 2,
            "returnLagSeasons": 1,
            "harvestPerWithdrawnGram": 2,
            "exogenousShockSpec": {
                "modelVersion": "IID_SHARED_STATE_V1",
                "states": [{"stateId": "base", "probability": 1.0, "requestedGrams": 6000, "lossFraction": 0.0, "returnFraction": 1.0, "acceptedFraction": 1.0, "delaySeasons": 0}],
            },
        },
    }


def run_all() -> dict:
    results: list[dict] = []

    def record(test_id: str, title: str, fn):
        t0 = time.monotonic()
        try:
            detail = fn()
            results.append({
                "id": test_id,
                "title": title,
                "status": "PASS",
                "durationMs": round((time.monotonic() - t0) * 1000, 1),
                "detail": detail,
            })
        except Exception as exc:
            results.append({
                "id": test_id,
                "title": title,
                "status": "FAIL",
                "durationMs": round((time.monotonic() - t0) * 1000, 1),
                "error": f"{type(exc).__name__}: {exc}",
            })

    with tempfile.TemporaryDirectory(prefix="vg_cli_v083_") as tmp:
        tmp_path = Path(tmp)

        # CLI-01: default profile (whole-packet enforced -> M1 returns 422)
        def test_cli_01():
            data_dir = tmp_path / "cli01_default"
            port = _free_port()
            proc, base, actual_port, token = _start_launcher(
                LAUNCHER, ["--demo-profile", "default", "--port", str(port), "--data-dir", str(data_dir)]
            )
            try:
                st, health, _ = _http_json(f"{base}/v1/health")
                assert st == 200
                assert health["demoProfile"] == "default", health
                assert health["persistedPacketEnforcement"] is True, health
                cookie, csrf = _auth_session(base, token)
                variety_id, season_id = _first_variety_and_season(base, cookie)
                st_m1, m1_body, _ = _http_json(
                    f"{base}/v1/planning/simulation/preview",
                    method="POST",
                    payload=_sim_payload(season_id, variety_id),
                    headers={"Origin": base, "Cookie": cookie, "X-VG-CSRF": csrf},
                )
                assert st_m1 == 422 and "SIMULATION_REJECTED" in json.dumps(m1_body), f"Expected 422 SIMULATION_REJECTED for default profile M1, got {st_m1}: {m1_body}"
                return {"port": actual_port, "m1Status": st_m1, "demoProfile": health["demoProfile"]}
            finally:
                _stop_launcher(proc)

        record("CLI-01", "--demo-profile default enforces whole packets (M1 422)", test_cli_01)

        # CLI-02: m1-nonpacket-demo profile (non-packet -> M1 returns 201)
        def test_cli_02():
            data_dir = tmp_path / "cli02_nonpacket"
            port = _free_port()
            proc, base, actual_port, token = _start_launcher(
                LAUNCHER, ["--demo-profile", "m1-nonpacket-demo", "--port", str(port), "--data-dir", str(data_dir)]
            )
            try:
                st, health, _ = _http_json(f"{base}/v1/health")
                assert st == 200
                assert health["demoProfile"] == "m1-nonpacket-demo", health
                assert health["persistedPacketEnforcement"] is False, health
                cookie, csrf = _auth_session(base, token)
                variety_id, season_id = _first_variety_and_season(base, cookie)
                st_m1, m1_body, _ = _http_json(
                    f"{base}/v1/planning/simulation/preview",
                    method="POST",
                    payload=_sim_payload(season_id, variety_id),
                    headers={"Origin": base, "Cookie": cookie, "X-VG-CSRF": csrf},
                )
                assert st_m1 == 200, f"Expected 200 for m1-nonpacket-demo M1 simulation, got {st_m1}: {m1_body}"
                return {
                    "port": actual_port,
                    "m1Status": st_m1,
                    "keys": sorted(m1_body.keys())[:6],
                }
            finally:
                _stop_launcher(proc)

        record("CLI-02", "--demo-profile m1-nonpacket-demo supports Astra M1 (200)", test_cli_02)

        # CLI-03: Fresh isolated --data-dir creates DB & backups inside that dir without touching local_data/
        def test_cli_03():
            data_dir = tmp_path / "cli03_isolated"
            default_local_data = ROOT / "local_data"
            existed_before = default_local_data.exists()
            port = _free_port()
            proc, _, _, _ = _start_launcher(
                LAUNCHER, ["--demo-profile", "default", "--port", str(port), "--data-dir", str(data_dir)]
            )
            try:
                db_file = data_dir / "vithaiguard_synthetic.sqlite3"
                backups_dir = data_dir / "backups"
                assert db_file.exists() and db_file.stat().st_size > 0
                assert backups_dir.is_dir()
                if not existed_before:
                    assert not default_local_data.exists(), "local_data/ should not be created when --data-dir is explicit"
                return {"dbBytes": db_file.stat().st_size, "backupsDirExists": True}
            finally:
                _stop_launcher(proc)

        record("CLI-03", "Fresh isolated --data-dir isolates DB and backups", test_cli_03)

        # CLI-04: Reopen existing compatible DB in --data-dir
        def test_cli_04():
            data_dir = tmp_path / "cli04_reopen"
            port1 = _free_port()
            proc1, base1, _, token1 = _start_launcher(
                LAUNCHER, ["--demo-profile", "default", "--port", str(port1), "--data-dir", str(data_dir)]
            )
            created_vid = "VAR-CLI04-PERSIST"
            try:
                cookie, csrf = _auth_session(base1, token1)
                st_v, v_body, _ = _http_json(
                    f"{base1}/v1/varieties",
                    method="POST",
                    payload={
                        "varietyId": created_vid,
                        "varietyCode": "CLI04",
                        "cropType": "PADDY",
                        "nameEn": "CLI-04 Persisted Variety",
                        "nameTa": "CLI-04 வகை",
                        "enforceWholePackets": False,
                    },
                    headers={"Origin": base1, "Cookie": cookie, "X-VG-CSRF": csrf},
                )
                assert st_v == 201, f"Variety create failed: {st_v} {v_body}"
            finally:
                _stop_launcher(proc1)

            port2 = _free_port()
            proc2, base2, _, token2 = _start_launcher(
                LAUNCHER, ["--demo-profile", "default", "--port", str(port2), "--data-dir", str(data_dir)]
            )
            try:
                cookie2, _ = _auth_session(base2, token2)
                st_snap, snap, _ = _http_json(
                    f"{base2}/v1/snapshot",
                    headers={"Cookie": cookie2},
                )
                assert st_snap == 200
                vids = {v["variety_id"] for v in snap.get("varieties", [])}
                assert created_vid in vids, f"Persisted variety {created_vid} missing after reopen: {vids}"
                return {"reopenedVarietyId": created_vid}
            finally:
                _stop_launcher(proc2)

        record("CLI-04", "Reopening existing compatible DB preserves operational data", test_cli_04)

        # CLI-05: Incompatible profile mismatch exits 2 without mutating DB
        def test_cli_05():
            data_dir = tmp_path / "cli05_mismatch"
            port = _free_port()
            proc, _, _, _ = _start_launcher(
                LAUNCHER, ["--demo-profile", "default", "--port", str(port), "--data-dir", str(data_dir)]
            )
            _stop_launcher(proc)
            db_file = data_dir / "vithaiguard_synthetic.sqlite3"
            before_hash = _sha256_file(db_file)

            res = subprocess.run(
                [
                    sys.executable,
                    str(LAUNCHER),
                    "--demo-profile",
                    "m1-nonpacket-demo",
                    "--port",
                    str(_free_port()),
                    "--data-dir",
                    str(data_dir),
                ],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                timeout=15,
            )
            after_hash = _sha256_file(db_file)
            assert res.returncode == 2, f"Expected exit code 2, got {res.returncode}; stderr={res.stderr}"
            assert "DEMO_PROFILE_DB_MISMATCH" in res.stderr, res.stderr
            assert before_hash == after_hash, "DB was mutated on profile mismatch!"
            return {"exitCode": res.returncode, "dbUnchanged": True, "sha256": before_hash}

        record("CLI-05", "Incompatible --demo-profile rejected (exit 2) with zero DB mutation", test_cli_05)

        # CLI-06: Occupied-port fallback
        def test_cli_06():
            data_dir = tmp_path / "cli06_port_fallback"
            blocker = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            blocker.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            blocker.bind(("127.0.0.1", 0))
            blocker.listen(1)
            occupied_port = int(blocker.getsockname()[1])
            try:
                proc, base, actual_port, _ = _start_launcher(
                    LAUNCHER, ["--demo-profile", "default", "--port", str(occupied_port), "--data-dir", str(data_dir)]
                )
                try:
                    assert actual_port > occupied_port, f"Expected fallback port > {occupied_port}, got {actual_port}"
                    st, health, _ = _http_json(f"{base}/v1/health")
                    assert st == 200 and health["status"] == "ok"
                    return {"occupiedPort": occupied_port, "fallbackPort": actual_port}
                finally:
                    _stop_launcher(proc)
            finally:
                blocker.close()

        record("CLI-06", "Occupied preferred port automatically falls back to free loopback port", test_cli_06)

        # CLI-07: Graceful SIGTERM exit 0
        def test_cli_07():
            data_dir = tmp_path / "cli07_sigterm"
            proc, base, _, _ = _start_launcher(
                LAUNCHER, ["--demo-profile", "default", "--port", str(_free_port()), "--data-dir", str(data_dir)]
            )
            st, _, _ = _http_json(f"{base}/v1/health")
            assert st == 200
            rc = _stop_launcher(proc)
            assert rc == 0, f"Expected graceful SIGTERM exit code 0, got {rc}"
            return {"sigtermExitCode": rc}

        record("CLI-07", "Graceful SIGTERM shutdown exits cleanly with code 0", test_cli_07)

        # CLI-08: Restart persistence + old session rejected 401 + credentialsConfigured=False
        def test_cli_08():
            data_dir = tmp_path / "cli08_restart"
            proc1, base1, _, token1 = _start_launcher(
                LAUNCHER, ["--demo-profile", "default", "--port", str(_free_port()), "--data-dir", str(data_dir)]
            )
            try:
                old_cookie, _ = _auth_session(base1, token1)
                st_ok, _, _ = _http_json(f"{base1}/v1/snapshot", headers={"Cookie": old_cookie})
                assert st_ok == 200
            finally:
                rc1 = _stop_launcher(proc1)
                assert rc1 == 0

            proc2, base2, _, _ = _start_launcher(
                LAUNCHER, ["--demo-profile", "default", "--port", str(_free_port()), "--data-dir", str(data_dir)]
            )
            try:
                st_health, health, _ = _http_json(f"{base2}/v1/health")
                assert st_health == 200
                assert health["credentialsConfigured"] is False, health
                st_old, _, _ = _http_json(f"{base2}/v1/snapshot", headers={"Cookie": old_cookie})
                assert st_old == 401, f"Expected old session cookie to be rejected 401, got {st_old}"
                return {"postRestartCredentialsConfigured": health["credentialsConfigured"], "oldCookieStatus": st_old}
            finally:
                _stop_launcher(proc2)

        record("CLI-08", "Restart invalidates prior session (401) and requires fresh runtime credentials", test_cli_08)

        # CLI-09: Relocated source directory execution + live M2/M4 worker call
        def test_cli_09():
            reloc_root = tmp_path / "relocated_vithaiguard"
            reloc_root.mkdir()
            for sub in ["backend", "contracts", "demo", "engine", "frontend", "launcher", "localization"]:
                shutil.copytree(
                    ROOT / sub,
                    reloc_root / sub,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
                )
            reloc_data = tmp_path / "cli09_reloc_data"
            proc, base, actual_port, token = _start_launcher(
                reloc_root / "launcher" / "start_local.py",
                ["--demo-profile", "default", "--port", str(_free_port()), "--data-dir", str(reloc_data)],
                cwd=reloc_root,
            )
            try:
                cookie, csrf = _auth_session(base, token)
                variety_id, season_id = _first_variety_and_season(base, cookie)
                qs = urllib.parse.urlencode({"seasonId": season_id, "varietyId": variety_id})
                # Live M2 reserve preview
                st_m2, m2_body, _ = _http_json(
                    f"{base}/v1/planning/reserve/preview?{qs}",
                    headers={"Cookie": cookie},
                )
                assert st_m2 == 200, f"Relocated M2 failed: {st_m2} {m2_body}"
                # Fetch a real lot_id from snapshot for M4 conservation preview
                _, snap_rel, _ = _http_json(f"{base}/v1/snapshot", headers={"Cookie": cookie})
                lot_id = snap_rel["lots"][0]["lot_id"]
                st_m4, m4_body, _ = _http_json(
                    f"{base}/v1/planning/conservation/preview",
                    method="POST",
                    payload={"targetSeasonId": season_id, "sources": {variety_id: {"sourceLotId": lot_id, "windowDaysRemaining": 45}}, "netPlotSlots": 2},
                    headers={"Origin": base, "Cookie": cookie, "X-VG-CSRF": csrf},
                )
                assert st_m4 == 200, f"Relocated M4 failed: {st_m4} {m4_body}"
                return {
                    "relocatedPort": actual_port,
                    "m2Status": st_m2,
                    "m4Status": st_m4,
                }
            finally:
                _stop_launcher(proc)

        record("CLI-09", "Relocated source directory executes cleanly with live M2/M4 worker calls", test_cli_09)

    passed = sum(1 for r in results if r["status"] == "PASS")
    failed = sum(1 for r in results if r["status"] == "FAIL")
    report = {
        "suite": "VithaiGuard v0.8.3 CLI Launcher & Delivery Lifecycle Suite (WS5)",
        "passed": passed,
        "failed": failed,
        "total": len(results),
        "results": results,
    }
    EVIDENCE_PATH.parent.mkdir(parents=True, exist_ok=True)
    EVIDENCE_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"V083 CLI Launcher & Delivery Suite: {passed}/{len(results)} PASS, {failed} FAIL")
    for r in results:
        print(f"  [{r['status']}] {r['id']}: {r['title']} ({r['durationMs']} ms)")
        if r["status"] != "PASS":
            print(f"         ERROR: {r.get('error')}")
    if failed:
        raise SystemExit(1)
    return report


if __name__ == "__main__":
    run_all()
