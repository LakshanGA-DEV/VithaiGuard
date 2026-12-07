# Candidate status — v0.9.2 (current)

Release authorization remains on **HOLD**. v0.9.2 adds security hardening, a redesigned interface, demo-screenshot capture, helper scripts and repository documentation; see `app/CHANGELOG.md`. Source manifest SHA-256 `d013a406dd0cd70adbadb70a286ce987ce7697e51fb861c38455b04b8066ca60` (225 entries).

Checked on 2026-12-07 in the Linux review environment (FastAPI and npm packages unavailable):

| Verification | Result |
|---|---|
| Source manifest | 225/225 |
| Bridge manifest | 56/56 (Bridge files unchanged) |
| Bridge unit tests | 64/64 |
| Engine property checks | 4/4 |
| Owner-host pipeline tests | 7/7 |
| Security static checks (new) | 4/4: SQL-injection guard, 64-bit IDs, identifier validation, crafted-backup rejection |
| Localization validation | Pass, 25 terms flagged `[VERIFY]` |
| Fallback UI script | `node --check` passes |
| Changed TypeScript files | Syntax check passes; full typecheck needs the owner Mac |
| UI design preview | Rendered in Chrome from the real stylesheet (`docs/screenshots/design_preview_*.png`) |

Owner Mac, 7 Dec 2026, **v0.9.1**: source manifest 221/221, `npm ci`, typecheck, Vitest 8/8 and Vite build passed; the run stopped at the live asset check (HTTP 404, fixed in `e07cc62`).

**Still required for v0.9.2 on the owner Mac:** backend suites and runtime security tests (`scripts/run_backend_tests.sh`), the full owner-host pipeline with 24 browser cases (`scripts/owner_host_frontend_verify.sh`), and the dependency audit (`scripts/run_dependency_audit.sh`).

**Project-lead items that keep the release on HOLD:** 26 policy decisions (including credential lifecycle S2 and backup encryption S5), the Tamil agronomy review of 25 terms, and field validation.

---

# Historical status — v0.9.1

Release authorization remains on **HOLD**. v0.9.1 changes only the test harness, adds engine property tests and updates version labels; see `app/CHANGELOG.md`.

Checked on 2026-12-07 (Linux; FastAPI and npm packages unavailable):

| Verification | Result |
|---|---|
| Source manifest | 221/221 |
| Bridge manifest | 56/56 |
| Bridge unit tests | 64/64 |
| Engine property checks (new) | 4/4, 650 optimality comparisons |
| Owner-host pipeline tests | 7/7 |
| Localization validation | Pass, 25 terms flagged `[VERIFY]` |
| Playwright discovery | 12/12 per profile (24 total); not executed |
| Vitest, Vite build, 14 backend suites, browser tests | NOT RUN |

Full matrix: `docs/engineering/EXECUTION_CHECKLIST.md`.

---

# Historical status — v0.9.0

Checked on 2026-12-07 (Linux, FastAPI not installed):

| Verification | Result |
|---|---|
| Source manifest | 218/218 |
| Bridge manifest | 56/56 |
| Bridge unit tests | 64/64 |
| Owner-host pipeline tests | 7/7 |
| Localization validation | Pass, 25 terms flagged `[VERIFY]` |
| Other 14 test and verification scripts | Not verified |

Owner Mac log (reported, not rerun here): typecheck, 8/8 unit tests and Vite build passed. The official owner-host run failed at the Vitest stage because Vitest loaded the Playwright spec. A direct Playwright run failed to load (`__dirname` in an ES module). No browser cases ran.

---

# Historical status — v0.8.3

Independent audit of the submitted source archive reproduced:

| Verification | Result |
|---|---|
| Root manifest | 171/171 |
| Original Bridge identity | 57/57 unchanged files |
| Product regression | 54/54 |
| Strict API contract | 483/483 |
| Stock adjustment | 30/30 |
| Actual restart and restoration | 5/5 |
| Concurrent approval | 6/6 |
| Original journeys | 10 pass, 2 policy-blocked |
| Default/non-packet CLI controls | Passed tested startup and mismatch controls |

These overlapping suites are not the full 91-item release acceptance. The entire launcher, Bridge, security and recovery suites were not independently rerun in the latest audit.

## Outstanding
- Actual dependency resolution, React typecheck/build, browser/accessibility tests and owner-device verification.
- Complete missing frontend workflows and committed-state checks.
- Proposed Wilson correction (75/75 isolated tests, baseline 60/75); original mathematical engine remains pinned.
- Proposed linked-reversal restriction remains inactive.
- Explicit review of pending semantic policy decisions, specification freeze and final scientific holdout.
- Faculty-supervised field validation, terminology review and competition eligibility.

Status: `CRITICAL_MAINTAINED_BACKEND_CORRECTIONS_VERIFIED — FINAL_AUTHORITY_AND_PLATFORM_ACCEPTANCE_HOLD`.
