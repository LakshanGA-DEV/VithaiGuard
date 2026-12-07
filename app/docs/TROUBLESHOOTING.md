# VithaiGuard v0.7.0 — Troubleshooting Guide

- **`401 Unauthorized`:** Session expired or missing cookie. Re-launch to obtain a fresh single-use `launcherToken`.
- **`403 Forbidden` (Host / Origin / CSRF):** Ensure requests target `http://127.0.0.1:<port>` or `http://localhost:<port>` and include the `X-VG-CSRF` header returned by `/v1/auth/exchange`.
- **`409 Conflict` (`STALE_SNAPSHOT`):** Inventory or requests changed after an M2 allocation draft was created. Re-run **Draft M2 Allocation** before approving.
- **`422 Unprocessable Entity` on `/v1/returns`:** Expected fail-closed behavior (`C05` awaiting Project Lead approval). Isolated synthetic proof runs only via `/v1/experimental/c05/*` with `X-VG-EXPERIMENTAL-POLICY: C05_SYNTHETIC_ISOLATED`.
- **Formula-Injection Rejection on XLSX/CSV Import:** Cells beginning with `=`, `+`, `-`, `@` are rejected to prevent spreadsheet formula injection.
