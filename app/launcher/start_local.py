"""VithaiGuard v0.8.8 Canonical Localhost Launcher (Offline-First, Loopback-Only).

Supports `--demo-profile {default,m1-nonpacket-demo}`, `--port <int>` or positional `<port>`,
explicit `--data-dir` (defaulting to isolated per-profile directories), automatic port-conflict
fallback, startup diagnostics, and graceful SIGINT/SIGTERM shutdown.
Note: Reproducible source launcher; native macOS/Windows bundles require target hardware verification.
"""
from __future__ import annotations

import argparse
import signal
import socket
import sys
import threading
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import uvicorn
from backend.app import create_app


def find_available_port(preferred: int, host: str = "127.0.0.1", max_tries: int = 20) -> int:
    if preferred == 0:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind((host, 0))
            return int(s.getsockname()[1])
    if preferred < 0 or preferred > 65535:
        raise ValueError(f"Invalid loopback port: {preferred}")
    for offset in range(max_tries):
        cand = preferred + offset
        if cand > 65535:
            break
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind((host, cand))
                return cand
            except OSError:
                continue
    raise RuntimeError(f"No available loopback port found in range {preferred}-{preferred + max_tries - 1}")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="start_local.py",
        description="Launch VithaiGuard v0.8.8 offline localhost server (127.0.0.1 only).",
    )
    parser.add_argument("positional_port", nargs="?", type=int, default=None, help="Optional positional loopback port")
    parser.add_argument("--port", type=int, default=None, help="Loopback port (default: 8765)")
    parser.add_argument(
        "--demo-profile",
        choices=["default", "m1-nonpacket-demo"],
        default="default",
        help="Synthetic demo fixture profile (default: whole-packet; m1-nonpacket-demo: non-packet M1 compatible)",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=None,
        help="Explicit isolated application data & backup directory (default: local_data/<demo-profile>)",
    )
    parser.add_argument("--no-seed", action="store_true", help="Do not seed synthetic demo data on fresh DB")
    parser.add_argument(
        "--launcher-token-ttl-seconds",
        type=float,
        default=300.0,
        help="Lifetime of the single-use launcher token in seconds (SEC-02; default 300, approved by the project lead as D15 on 7 Dec 2026)",
    )
    parser.add_argument(
        "--open-browser",
        action="store_true",
        help="Open the default browser already signed in to view (the one-time code travels after '#', which browsers never send)",
    )
    return parser.parse_args(argv)


def _open_browser_when_ready(server: uvicorn.Server, url: str) -> None:
    for _ in range(100):
        if server.started:
            webbrowser.open(url)
            return
        time.sleep(0.1)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    preferred_port = args.port if args.port is not None else (args.positional_port if args.positional_port is not None else 8765)
    port = find_available_port(preferred_port, "127.0.0.1")

    data_dir: Path = (args.data_dir if args.data_dir is not None else (ROOT / "local_data" / args.demo_profile)).resolve()
    backup_dir = data_dir / "backups"
    data_dir.mkdir(parents=True, exist_ok=True)
    backup_dir.mkdir(parents=True, exist_ok=True)
    db_path = data_dir / "vithaiguard_synthetic.sqlite3"

    try:
        app = create_app(
            db_path=db_path,
            seed_synthetic=(not args.no_seed and not db_path.exists()),
            backup_dir=backup_dir,
            demo_profile=args.demo_profile,
            launcher_token_ttl_seconds=args.launcher_token_ttl_seconds,
        )
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr, flush=True)
        return 2

    token = app.state.vg["security"].launcher_token
    ui_mode = app.state.vg["ui_mode"]
    eff_profile = app.state.vg["demo_profile"]

    print("=" * 72)
    print("VithaiGuard v0.9.4 — Offline Localhost Synthetic Candidate")
    print(f"  URL            : http://127.0.0.1:{port}")
    print(f"  Demo Profile   : {eff_profile}")
    print(f"  UI Mode        : {ui_mode}")
    print(f"  Data Directory : {data_dir}")
    print(f"  Backup Dir     : {backup_dir}")
    print(f"  Database       : {db_path}")
    ttl = app.state.vg["security"].launcher_token_ttl_seconds
    expiry = f"expires in {int(ttl)} s; restart to get a new one" if ttl else "no expiry"
    print(f"  Launcher Token : {token}  (single-use, {expiry})")
    print("  Press Ctrl+C for graceful shutdown.")
    print("=" * 72, flush=True)

    config = uvicorn.Config(app=app, host="127.0.0.1", port=port, log_level="info")
    server = uvicorn.Server(config)

    def _handle_sig(signum, _frame):
        print(f"\nReceived signal {signum}; shutting down VithaiGuard cleanly...", flush=True)
        server.should_exit = True

    signal.signal(signal.SIGINT, _handle_sig)
    signal.signal(signal.SIGTERM, _handle_sig)
    if args.open_browser:
        threading.Thread(target=_open_browser_when_ready, args=(server, f"http://127.0.0.1:{port}/#start={token}"), daemon=True).start()
    server.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
