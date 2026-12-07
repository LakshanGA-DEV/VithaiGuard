# VithaiGuard — Engineering Execution Checklist

**Last updated:** 7 December 2026 · **Candidate:** v0.9.2 (`app/`) · **Release status:** HOLD

> **v0.9.3 update (7 Dec 2026):** owner-laptop verdict PASS — backend 18/18, browser 24/24, manifest 227/227, dependency audits clean; new sidebar dashboard on real data. The three conflicting decision registers are consolidated into `docs/project-lead/DECISIONS.md` (D01–D31). Estimated completion about 87/100: the remaining points are project-lead decisions, Tamil review, one seed-bank conversation, organiser confirmation and the demo video (all prepared in `docs/project-lead/`).
>
> **v0.9.2 update:** S1, S3, S4 and a new S7 are fixed (runtime tests pending on the owner Mac); SQL-injection guard test added; UI redesigned; README, LICENSE (MIT), SECURITY.md and `docs/PROJECT_EXPLAINED.md` added; `RELEASE_STATUS.md` and `ARTIFACTS.md` moved to `docs/release/`. Current verification: `docs/release/RELEASE_STATUS.md`. The rows below record the v0.9.1 audit.
Update this file whenever work completes, so the next session can resume without re-reading the repository.

Status words: **PASS** verified with evidence · **FAIL** · **BLOCKED** external dependency missing · **HOLD** needs a decision or further verification · **NOT RUN** no execution evidence.

## 1. Environment limits of the 7 Dec session

Linux, Python 3.13.18, Node 22.23.5, global Playwright 1.63.0 (no browsers), global TypeScript. **pip and npm installs were refused**, so FastAPI, httpx, Vite, Vitest and Chromium were unavailable. The full stack must run on the owner Mac.

## 2. Engineering inventory

| Area | Condition found | Action in v0.9.1 | Priority | Verification |
|---|---|---|---|---|
| Test harness: Playwright | Spec used CommonJS `__dirname` in an ES module, so 0 tests loaded | Fixed with `import.meta.url` | Critical | Discovery 12/12 per profile, titles match the mandatory list — **PASS** |
| Test harness: Vitest | Vitest imported the Playwright spec; owner-host run failed at the `vitest` stage | Added `frontend/vitest.config.ts` (unit tests only, Vite config merged) | Critical | **NOT RUN** (no npm) |
| Mathematics M2/M3 | Engine pinned at `1.0.0-review` | Added independent property tests | High | 4/4, 650 optimality comparisons — **PASS** |
| Mathematics M1 Wilson interval | Baseline 60/75; correction proposal 75/75 in isolation | None; adopting it needs mathematical-authority and project-lead approval | High | **HOLD** |
| Backend / database | 14 suites need FastAPI | None | High | **NOT RUN** |
| Frontend build and UI | Owner Mac: typecheck, 8/8 unit tests, build passed | No UI changes (cannot verify visually here) | High | Reported, not rerun |
| Browser acceptance | Never executed against the compiled app | Harness fixed | Critical | **NOT RUN** |
| Offline operation | Loopback-only, zero external URLs (historical audit) | None | High | Historical only |
| Security | Static review | Findings S1–S6 recorded | High | See `SECURITY_REVIEW.md` |
| Tamil localisation | 244/244 keys; 25 terms flagged | None | Medium | Validator **PASS**; expert review **HOLD** |
| Documentation | Registers conflict on C-numbers; some evidence missing | Reference inventory and conflicts recorded | Medium | Review |
| Policy decisions | 26 pending | None (project lead's authority) | High | **HOLD** |
| RIDE application | Detailed rules not obtained | Draft dossier | High | **HOLD** pending organiser format |

## 3. Test evidence matrix (7 Dec 2026, Linux review environment)

| Category | Suite | Executed | Passed | Failed | Blocked / not run | Evidence |
|---|---|---:|---:|---:|---:|---|
| Integrity | Source manifest | 221 | 221 | 0 | 0 | `scripts/verify_source_manifest.py` |
| Integrity | Bridge manifest | 56 | 56 | 0 | 0 | `engine/bridge_v04/verify_manifest.py` |
| Unit (engine) | Bridge unit tests | 64 | 64 | 0 | 0 | `unittest discover` |
| Mathematical | Property checks | 4 | 4 | 0 | 0 | `tests/test_v091_math_properties.py` |
| Localisation | Translation validator | 1 | 1 | 0 | 0 | `localization/validate_translations.py` |
| Tooling | Owner-host pipeline | 7 | 7 | 0 | 0 | `tests/test_v090_owner_host_pipeline.py` |
| E2E | Playwright discovery | 24 | 24 listed | 0 | 0 | `playwright test --list`, both profiles |
| E2E | Playwright execution | 0 | — | — | 24 NOT RUN | Needs Chromium and backend |
| Unit (frontend) | Vitest | 0 | — | — | NOT RUN | Needs npm packages |
| Integration / HTTP / security / recovery / performance | 14 backend scripts | 0 | — | — | 14 NOT RUN | `ModuleNotFoundError: fastapi` / `httpx` |
| Security (dynamic) | — | 0 | — | — | NOT RUN | Static review only |
| Dependency audit | — | 0 | — | — | NOT RUN | No network |

## 4. Remaining tasks in order

- [ ] **Owner Mac:** `cd app && bash scripts/owner_host_frontend_verify.sh`; record every stage; fix defects found by the 24 browser cases
- [ ] **Owner Mac:** create a venv, `pip install -r backend/requirements-pydantic2.txt`, run all 14 backend scripts listed in `app/INSTALL_AND_VERIFY.md`
- [ ] Run `npm audit` and a Python dependency audit; update the security review
- [ ] Add HTTP security headers (S1) with a browser regression test
- [ ] Project lead: decide the policies needed for the demo (use topic names, not C-numbers); record the rest as postponed
- [ ] Decide on the Wilson correction (MATH-02)
- [ ] Tamil agronomy review of 25 flagged terms
- [ ] Confirm the RIDE 2027 entry format, eligibility and deadline with the organiser
- [ ] Reconcile `DECISION_REGISTER.md` with `SEMANTIC_DECISION_REGISTER.md`
- [ ] Re-derive the 91-item gate statuses for v0.9.x once the above have run
- [ ] UI design improvements: only after the browser suite passes, so changes can be checked

## 5. Completed

- [x] Authoritative version established (v0.9.0 at `8e2e747`, identical to the supplied pack)
- [x] Playwright ESM loading defect fixed and discovery verified
- [x] Vitest scope corrected (execution pending)
- [x] Independent M2/M3 property tests added and passing
- [x] v0.9.0 manifest preserved; v0.9.1 manifest generated (221/221)
- [x] Static security review and secret scan
- [x] Reference material inventory
- [x] RIDE dossier draft
