# VithaiGuard Security Review (v0.9.2)

**Date:** 7 December 2026
**Candidate:** v0.9.2 (source in `app/`). First written for v0.9.1; the findings table below shows the v0.9.2 status.
**Type:** Static source review and secret scan. This is not a penetration test or an independent security certification.

## 1. Scope

| In scope | Not covered |
|---|---|
| `app/backend/`, `app/launcher/`, `app/frontend/src/`, `app/frontend/static_fallback/`, `app/scripts/`, `app/engine/bridge_v04/` (read only) | Running the API: FastAPI is not installed and package installs are blocked in the review environment |
| Tracked files in the Git repository | Dependency vulnerability audit (`npm audit`, `pip-audit`): no network access |
| | Native macOS packaging, browser behaviour, shared-device testing |

## 2. Environment

Linux, Python 3.13.18, Node 22.23.5. Tools: `grep` pattern searches, manual code reading. No SAST tool (Bandit, Semgrep) or secret scanner (gitleaks) was available, and none could be installed.

## 3. Threat model summary

| Asset | Trust boundary | Main threats | Existing controls |
|---|---|---|---|
| SQLite ledger (stock, loans, audit chain) | Local file on the coordinator's device | Tampering, loss, disclosure on a shared device | Integer-gram ledger, DB triggers, SHA-256 hash-chained `audit_events`, guarded backup/restore |
| Role credentials (coordinator PIN, admin passphrase) | Process memory | Guessing, session theft | PBKDF2-SHA256 (100,000 iterations), `hmac.compare_digest`, 10-attempt lockout |
| Session | Browser ↔ `127.0.0.1` server | CSRF, DNS rebinding, cross-origin calls | HttpOnly + SameSite=Strict cookie, `X-VG-CSRF` token, loopback Host and Origin checks |
| Launcher token | Operator console | Anyone who sees it can open the first session | Single use; optional TTL proposal (`SEC02`, not activated) |
| Backups | Local files | Disclosure | Labelled unencrypted; encryption decision `DB-05` pending |
| Dependencies | npm and PyPI | Supply-chain compromise | Lockfile with integrity hashes; no audit run in this review |

## 4. Findings

| ID | Severity | Finding | Evidence | Status |
|---|---|---|---|---|
| S1 | Medium | No HTTP security headers were set on responses. | Before v0.9.2: no match in `app/backend/*.py` | **FIXED in v0.9.2, runtime test pending on owner host.** `security.SECURITY_HEADERS` (CSP `script-src 'self'`, `frame-ancestors 'none'`, `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Permissions-Policy`, COOP/CORP) is applied by the HTTP middleware to every response, including 403/415 rejections. `tests/test_v092_security_hardening.py::test_security_headers_everywhere` checks it; the 24 browser tests confirm the CSP does not break the UI. |
| S2 | Medium | Role credentials exist only in process memory. After every restart, whichever session first redeems the launcher token sets new credentials, so admin protection depends entirely on custody of the launcher token. | `backend/security.py` `bootstrap_credentials`; `backend/app.py` `/v1/auth/bootstrap-credentials` accepts any role | **HOLD** — tied to pending decisions C04/C09 (credential lifecycle) |
| S3 | Low | The unlock lockout never decayed, so 10 failures blocked unlocking until restart. | `backend/security.py` `unlock_role` | **FIXED in v0.9.2, runtime test pending on owner host.** After 10 failures, unlocking is refused for 5 minutes (`UNLOCK_LOCKOUT_SECONDS`), then the counter resets. Test: `test_unlock_lockout_expires`. |
| S4 | Low | Record IDs used 32 random bits (`token_hex(4)`). | `backend/*.py` ID generation | **FIXED in v0.9.2.** All generated IDs use `token_hex(8)` (64 bits). A static test fails if `token_hex(4)` returns. |
| S5 | Medium | Backups are unencrypted, so a shared device exposes seed-bank and borrower records. | `SEMANTIC_DECISION_REGISTER.md` DB-05, P-KEY | **HOLD** — decision pending |
| S6 | High (backend), dev-only (frontend) | Audit run on the owner Mac, 7 Dec 2026. **Backend:** `starlette 0.41.3` (pulled in by FastAPI 0.115.6) has 7 distinct advisories, fixed in versions up to 1.3.1. **Frontend shipped code:** `npm audit --omit=dev` found 0 vulnerabilities. **Frontend dev tools only:** vitest, vite/esbuild and tinypool have 6 advisories (2 critical in tinypool, the test worker pool); they affect the test runner and dev server, not the built UI. | `scripts/run_dependency_audit.sh` output, owner Mac | **OPEN, fix prepared.** `scripts/upgrade_vulnerable_dependencies.sh` upgrades FastAPI/Starlette, Vite, Vitest and the React plugin on a branch, requires both audits to be clean, and only commits if every backend suite and all 24 browser tests pass. |
| S7 | Low | During backup verification, table names read from the uploaded backup's `sqlite_master` were placed into SQL inside double quotes. A crafted backup with a quote in a table name could alter that read-only query. | `backend/recovery.py` `compute_logical_state` | **FIXED in v0.9.2.** Names must match `^[A-Za-z_][A-Za-z0-9_]{0,63}$` or the backup is rejected. Tests: `test_recovery_validates_backup_table_names`, `test_recovery_rejects_crafted_backup` (both pass in the review environment). |

## 5. Checks with no finding

| Check | Result |
|---|---|
| SQL injection | Every query that uses request data is parameterised. f-string SQL is limited to fixed internal table names and validated identifiers; an AST-based test (`test_no_unapproved_dynamic_sql`) fails on any new string-built SQL. Runtime tests send injection payloads through the API (`test_sql_injection_payload_is_stored_as_data`, `test_injection_in_query_parameters_does_not_error`). |
| `eval`, `exec`, `shell=True`, `os.system`, `pickle`, unsafe YAML | None in backend or launcher; `subprocess.run` uses argument lists with `sys.executable` |
| Frontend HTML injection sinks | No `dangerouslySetInnerHTML`, `innerHTML` or `eval` in `frontend/src` or `static_fallback` |
| Server bind address | `127.0.0.1` only (`launcher/start_local.py`) |
| Hard-coded credentials in application source | None; test fixtures contain disposable synthetic credentials only |
| Secret patterns in tracked files (GitHub tokens, `sk-` keys, AWS keys, private-key blocks) | None found |
| Prohibited binaries tracked (`.exe`, `.msi`, `.dmg`, `.dll`, `.so`, `.bin`, `.app`) | None |

One archive is tracked: `app/proposals/VithaiGuard_Astra_1.0.1-review_Adoption_Proposal/Astra_1.0.1-review.zip`. It is kept on purpose, because the adoption proposal pins its SHA-256 as the identity of the proposed engine.

## 6. Historical evidence (not rerun here)

`app/evidence/SECURITY_HARDENING_PROOF.json` reports 11/11 controls (loopback, launcher, session, RBAC, CSRF) from an earlier sandbox run. Re-run these on the owner host before relying on them.

## 7. Required next steps

1. On the owner host, run `bash app/scripts/run_backend_tests.sh` (includes the v0.9.2 security tests) and the owner-host browser pipeline.
2. Run `bash app/scripts/run_dependency_audit.sh` and record the results here (S6).
3. Decide the credential lifecycle (S2) and backup encryption (S5). These are project-lead decisions, not code defects.

## 8. Reporting a vulnerability

See [`SECURITY.md`](../../SECURITY.md).
