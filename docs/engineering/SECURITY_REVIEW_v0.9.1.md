# VithaiGuard v0.9.1 — Security Review

**Date:** 7 December 2026
**Candidate:** v0.9.1 (source in `app/`)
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
| S1 | Medium | No HTTP security headers (Content-Security-Policy, `X-Content-Type-Options`, frame protection, `Referrer-Policy`) are set on responses. Loopback binding and Host/Origin checks reduce exposure, but headers are cheap defence in depth. | No match for these headers in `app/backend/*.py` | **HOLD** — not changed here, because a CSP cannot be checked against the compiled React UI without a browser run. Add with a browser test on the owner host. |
| S2 | Medium | Role credentials exist only in process memory. After every restart, whichever session first redeems the launcher token sets new credentials, so admin protection depends entirely on custody of the launcher token. | `backend/security.py` `bootstrap_credentials`; `backend/app.py` `/v1/auth/bootstrap-credentials` accepts any role | **HOLD** — tied to pending decisions C04/C09 (credential lifecycle) |
| S3 | Low | The unlock lockout counter is global and never decays. After 10 failures, no one can unlock until the server restarts. This is a local denial of service rather than a bypass. | `backend/security.py` lines 176–189 | Documented; acceptable for a single-operator localhost app, revisit before multi-user use |
| S4 | Low | Record IDs use `secrets.token_hex(4)` (32 random bits). A collision would hit a `PRIMARY KEY` constraint and fail the write rather than corrupt data. The likelihood is small at seed-bank scale. Rejection on collision has not been tested. | `backend/app.py` ID generation; schema `PRIMARY KEY` columns | Documented |
| S5 | Medium | Backups are unencrypted, so a shared device exposes seed-bank and borrower records. | `SEMANTIC_DECISION_REGISTER.md` DB-05, P-KEY | **HOLD** — decision pending |
| S6 | Info | Dependency vulnerabilities have not been audited. | No network access | **NOT RUN** |

## 5. Checks with no finding

| Check | Result |
|---|---|
| SQL built with f-strings | Only internal fixed table lists or names read from `sqlite_master`; no request data reaches them |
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

1. Install the backend on the owner host and run the API security suites (`tests/test_v07_hardening_and_benchmarks.py`, `tests/test_v071_audit_closure.py`).
2. Run `npm audit` and `pip-audit` (or equivalent) and record the results here.
3. Add security headers (S1) together with a browser regression test.
4. Decide the credential lifecycle (S2) and backup encryption (S5).

## 8. Reporting a vulnerability

No security contact has been set up. Until one exists, report issues privately to the project lead, not in a public issue.
