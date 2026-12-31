# Current status: main branch (31 December 2026)

After v0.9.4: a printable sharing sheet and the Seed Care & Knowledge screen; see "Unreleased" in `app/CHANGELOG.md`. Checked on Linux (Python 3.13):

| Verification | Result |
|---|---|
| Backend, engine, security, seed care and localisation suites | 21/21 PASS |
| Typecheck, unit tests, production build | PASS, 11/11 |
| Playwright with Chrome, profiles `default` and `m1-nonpacket-demo` | 14/14 + 14/14 PASS |
| Storage check against a separate calculation, 150 random lots | 0 differences |
| pip-audit and npm audit | No known vulnerabilities |

Still open: everything listed under v0.9.4 below, and the Tamil review of the new wording (`docs/engineering/TAMIL_REVIEW_SEED_CARE.md`). Synthetic data only (D26, D31).

---

# Status of v0.9.4 (26 December 2026)

Full audit, bug fixes and plain-language interface; see `app/CHANGELOG.md`. Checked on Linux (Python 3.13, Node 22):

| Verification | Result |
|---|---|
| Backend, engine, security and localisation suites | 20/20 PASS |
| Typecheck, unit tests, production build | PASS, 11/11 |
| Playwright, profiles `default` and `m1-nonpacket-demo` | 13/13 + 13/13 PASS |
| pip-audit and npm audit | No known vulnerabilities |

Still open: the owner-host run on macOS for v0.9.4, the Tamil review (D28), the faculty review of the Wilson correction (D22/D23) and one seed-bank interview (D27). Synthetic data only (D26, D31).

---

# Release decision — 7 December 2026

The project lead accepted every recommendation in `docs/project-lead/DECISIONS.md`. Under **D31**, v0.9.3 is **authorized as a competition demo release on synthetic data only**; production use and real farmer data remain unauthorized (D26). Open items: the faculty review of the Wilson correction (D22/D23), the Tamil review (D28) and one seed-bank interview (D27). D15 (launcher token expires after 300 s) is implemented after the verified run below and needs one more owner-host run.

---

# Candidate status — v0.9.3 (current, verified on the owner Mac)

**Owner Mac, 7 Dec 2026, commit `bd7ce2d` (manifest `14173fb90b7fcb649fa62a6a32d528ec2bcd3d18b845876ccdd72e05efceb8e0`, 227 entries): owner-host verdict `PASS`.**

| Verification | Result |
|---|---|
| Backend, engine, security and localisation suites | 18/18 PASS |
| Source manifest, before and after the run | 227/227 |
| `npm ci`, typecheck, Vitest 8/8, Vite 8 build, live asset byte check | PASS |
| Playwright, profiles `default` and `m1-nonpacket-demo` | 12/12 + 12/12 PASS, identities reconciled |
| Sanitized evidence export | 8/8 profile files, verdict PASS |

Follow-up after the verified run (CSS, demo-screenshot capture and documentation): the reserve panel no longer overflows at 1280 px, kg values do not wrap, demo screenshots scroll to the top first, and the decision registers point to `docs/project-lead/DECISIONS.md`. **Re-verified on the owner Mac, 7 Dec 2026, commit `19ddfb8` (manifest `6c839fa3bb8dcd14ebf9a260e03310106b145a8c62d502c69bae8781d416eebe`): verdict `PASS`, Playwright 12/12 + 12/12, manifest 227/227 before and after.** (The backend suites were last run on `bd7ce2d`; no backend code changed since.)

Release authorization remains on **HOLD** for project-lead items only: 26 policy decisions (including S2 and S5), Tamil review (25 flagged terms plus 41 new labels), and field validation.

---

# Verified status — v0.9.2 (owner Mac)

**Owner Mac (Apple Silicon, macOS, Node 24.15, Python 3.13.9), 7 Dec 2026, upgrade commit `968c144`: owner-host verdict `PASS`.**

| Verification | Result |
|---|---|
| pip-audit (FastAPI 0.165.2, Starlette 1.10.0, Uvicorn 0.55.0, Pydantic 2.14.4, httpx 0.29.0) | No known vulnerabilities |
| npm audit, all dependencies (Vite 8.4.1, Vitest 5.1.2, @vitejs/plugin-react 6.3.1) | 0 vulnerabilities |
| Backend, engine, security and localisation suites | 18/18 PASS |
| Source manifest, before and after the run | 226/226 |
| `npm ci`, typecheck, Vitest, Vite build, live asset byte check | PASS (Vitest 8/8, 5 served assets identical) |
| Playwright, profile `default` | 12/12 PASS, identities reconciled |
| Playwright, profile `m1-nonpacket-demo` | 12/12 PASS, identities reconciled |
| Sanitized evidence export | 8/8 profile files, verdict PASS |

Release authorization remains on **HOLD** for project-lead items only: 26 policy decisions (including credential lifecycle S2 and backup encryption S5), Tamil agronomy review of 25 terms, and field validation. Known cosmetic item: the header still shows the old label "v0.8.8".

---

# Earlier v0.9.2 checks (same day)

Release authorization remains on **HOLD**. v0.9.2 adds security hardening, a redesigned interface, demo-screenshot capture, helper scripts and repository documentation; see `app/CHANGELOG.md`. Source manifest SHA-256 `135d8f2ee98cd9eaad3cc3fcdfa7e189363b1aa3c096a5de6f4a1a98f2e67fcb` (226 entries).

Checked on 2026-12-07 in the Linux review environment (FastAPI and npm packages unavailable):

| Verification | Result |
|---|---|
| Source manifest | 226/226 |
| Bridge manifest | 56/56 (Bridge files unchanged) |
| Bridge unit tests | 64/64 |
| Engine property checks | 4/4 |
| Owner-host pipeline tests | 7/7 |
| Security static checks (new) | 4/4: SQL-injection guard, 64-bit IDs, identifier validation, crafted-backup rejection |
| Localization validation | Pass, 25 terms flagged `[VERIFY]` |
| Fallback UI script | `node --check` passes |
| Changed TypeScript files | Syntax check passes; full typecheck needs the owner Mac |
| UI design preview | Rendered in Chrome from the real stylesheet (`docs/screenshots/design_preview_*.png`) |

Owner Mac, 7 Dec 2026, **v0.9.2** (`c847f5e`, upgraded dependencies): pip-audit and npm audit clean, backend **18/18**, browser tests **default profile 12/12 PASS**; `m1-nonpacket-demo` 01–04 PASS, 05 FAIL. The failure screen showed the adjustment as `committed`: the test's "drop the server reply" step (fetch the reply, then abort) raced, so the browser sometimes received the reply, and its banner check also passed while the request was still in flight. Test 05 now aborts the browser request first, sends the identical request to the server itself, and waits for the exact `ambiguous_pending_reconcile` status.

Owner Mac, 7 Dec 2026, **v0.9.2** (`2f1567c`): on the current dependencies, browser tests 01–04 PASS and test 05 hit a Playwright timing race. The audit-gated upgrade run (FastAPI 0.165.2, Starlette 1.10.0, Uvicorn 0.55.0, Pydantic 2.14.4, httpx 0.29.0, Vite 8.4.1, Vitest 5.1.2, @vitejs/plugin-react 6.3.1) gave **pip-audit clean, npm audit clean (0 vulnerabilities), backend 18/18, typecheck, Vitest 8/8, build, live asset check, browser tests 01–06 PASS**. Test 07 then failed on a wrong field path in the test (`result.totalRecommendedGrams` instead of `result.metrics.totalRecommendedGrams`; the app returned the correct 6,000 g). Both test issues are fixed; tests 08–12 and the second profile have not run yet.

Owner Mac, 7 Dec 2026, **v0.9.2** (`82d3c84`): backend suites **17/18 PASS**. Owner-host pipeline: manifest 226/226, `npm ci`, typecheck, Vitest 8/8, Vite build and the live asset byte check **PASS**; browser tests 01–02 **PASS**, test 03 **FAIL** (it read the page before the Tamil dictionary had loaded; the test now waits up to 10 s), tests 04–12 did not run. The remaining backend failure is the Selenium probe in `test_browser_acceptance.py`, which needs Linux-only binaries; it now skips with a stated reason, and the Playwright suite covers real-browser rendering.

Owner Mac, 7 Dec 2026, **v0.9.2** (`78afc41`): backend suites **15/18 PASS**, including the v0.9.2 runtime security tests. The 3 failures (`v082_frontend_demo`, `integrated_application`, `browser_acceptance_harness`) check the no-build fallback UI, while the Mac had a React build in `frontend/dist_react/`. They now request the fallback explicitly (`create_app(force_static_fallback=True)`); a rerun is needed to confirm. The owner-host pipeline stopped at the manifest check because those suites had rewritten tracked evidence files; `run_backend_tests.sh` now restores them. Dependency audit: see S6 in `docs/engineering/SECURITY_REVIEW.md`.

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
