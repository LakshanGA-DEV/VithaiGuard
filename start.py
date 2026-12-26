#!/usr/bin/env python3
"""One-command start for VithaiGuard on macOS, Linux and Windows.

    python3 start.py          (Windows: py start.py)

The first run prepares a private Python environment in ~/.vithaiguard and needs internet once.
After that it works offline. Nothing is installed system-wide; delete ~/.vithaiguard to remove it.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
APP = ROOT / "app"
HOME = Path(os.environ.get("VITHAIGUARD_HOME", Path.home() / ".vithaiguard"))


def prepare_python() -> Path:
    venv = HOME / "venv"
    python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    requirements = APP / "backend" / "requirements-pydantic2.txt"
    wanted = hashlib.sha256(requirements.read_bytes()).hexdigest()
    marker = venv / "installed.sha256"
    if python.exists() and marker.exists() and marker.read_text() == wanted:
        return python
    print("First run: preparing Python packages (about a minute, needs internet once)...", flush=True)
    subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True)
    subprocess.run([str(python), "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "-r", str(requirements)], check=True)
    marker.write_text(wanted)
    return python


def prepare_interface(rebuild: bool) -> None:
    frontend = APP / "frontend"
    if (frontend / "dist_react" / "index.html").exists() and not rebuild:
        return
    npm = shutil.which("npm")
    if npm is None:
        if not (frontend / "static_fallback" / "app.js").exists():
            raise SystemExit("Please install Node.js 20 or newer (nodejs.org), then run this again.")
        print("Note: Node.js was not found, so the simple built-in interface is used. Install Node.js 20+ for the full one.", flush=True)
        return
    print("First run: building the interface (needs internet once)...", flush=True)
    subprocess.run([npm, "ci", "--no-audit", "--no-fund"], cwd=frontend, check=True)
    subprocess.run([npm, "run", "build"], cwd=frontend, check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Start VithaiGuard with made-up demonstration data.")
    parser.add_argument("--profile", choices=["m1-nonpacket-demo", "default"], default="m1-nonpacket-demo",
                        help="m1-nonpacket-demo: loose seed, every feature works. default: seed given in whole 1 kg packets")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--rebuild", action="store_true", help="Build the interface again after changing its source")
    parser.add_argument("--no-browser", action="store_true", help="Do not open the browser")
    args = parser.parse_args()
    if sys.version_info < (3, 11):
        print("VithaiGuard needs Python 3.11 or newer.", file=sys.stderr)
        return 2
    try:
        python = prepare_python()
        prepare_interface(args.rebuild)
    except subprocess.CalledProcessError as exc:
        print(f"Setup stopped: {exc}. Check the internet connection and run this again.", file=sys.stderr)
        return 1
    command = [str(python), str(APP / "launcher" / "start_local.py"), "--demo-profile", args.profile, "--port", str(args.port),
               "--data-dir", str(HOME / "data" / args.profile)]
    if not args.no_browser:
        command.append("--open-browser")
    try:
        return subprocess.run(command, cwd=APP).returncode
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
