# Candidate status — v0.9.0 (current)

Release authorization remains on **HOLD**.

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
