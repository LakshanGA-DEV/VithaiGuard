# VithaiGuard v0.8.3 — Target Platform Delivery, Packaging & Uninstall Plan

> **Honest Platform Status:** Built and verified on Linux x86_64. Native macOS Apple Silicon (`.app`/`.dmg`) and Windows packaging/signing have **NOT** been executed in this Linux sandbox and MUST be built and independently verified on target hardware.

## 1. Critical Frozen-Packaging Architecture Risk (`sys.executable` Worker Dispatch)
`engine/bridge_v04/engine_boundary.py` executes the isolated Astra mathematical worker subprocess via:
```python
[sys.executable, str(ROOT / "engine_worker.py")]
```
Under a frozen PyInstaller bundle (`--onedir` or `--onefile`), `sys.executable` resolves to the **frozen bootloader binary** rather than a Python interpreter. Invoking the bootloader with `engine_worker.py` will NOT execute the isolated worker unless a separately approved, versioned frozen worker-dispatch adapter is implemented and verified on target hardware.

**Recommended Delivery Path for v0.8.3 (Without Altering Pinned Bridge v0.4):**
- Use **interpreter-based source delivery** (bundled/managed Python 3.11+ arm64 virtual environment + `launcher/start_local.py` + `launcher/VithaiGuard_macOS_Dev_Launcher.command`) so `engine/bridge_v04/` remains 100% byte-identical (`57/57` files) and `sys.executable` cleanly invokes the isolated worker.
- Do **not** ship an unverified PyInstaller bundle. Any future frozen `.app` / `.dmg` packaging must either bundle a real Python interpreter for worker invocation or obtain Project Lead approval for a versioned worker-dispatch adapter and verify live M1–M4 subprocess execution on Apple Silicon hardware.

## 2. macOS Apple Silicon (Primary Target — Interpreter-Based Source Delivery)
1. Install Python 3.11+ arm64 and Node.js 20+ arm64 on macOS.
2. Build the compiled React bundle on the internet-enabled host:
   ```bash
   cd frontend && npm install && npm run typecheck && npm test && npm run build
   ```
   Verify `frontend/dist_react/index.html` is produced (separate from `frontend/static_fallback/`).
3. Create the Python virtual environment and install dependencies:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r backend/requirements-pydantic2.txt
   ```
4. Launch VithaiGuard via the canonical loopback launcher:
   ```bash
   python3 launcher/start_local.py --demo-profile default --port 8765
   # Or for the non-packet Astra M1 synthetic demonstration:
   python3 launcher/start_local.py --demo-profile m1-nonpacket-demo --port 8765
   ```
   *(Or double-click `launcher/VithaiGuard_macOS_Dev_Launcher.command` after `chmod +x`.)*
5. Run strict compiled-React browser acceptance (Owner Release Gate v1.3):
   ```bash
   VG_BASE_URL=http://127.0.0.1:8765 VG_LAUNCHER_TOKEN=<token> npx playwright test tests/playwright_acceptance.spec.ts
   ```
6. **Uninstall:** Stop the localhost server (`Ctrl+C`), remove the VithaiGuard application directory (and `.venv`), and optionally archive or delete `local_data/` after exporting verified backups.

## 3. Windows 10/11 (Secondary — Untested)
- Requires independent build, launcher verification, firewall loopback check, and Playwright acceptance on Windows hardware before claiming compatibility.
