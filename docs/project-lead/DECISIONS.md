# VithaiGuard — Project-Lead Decision Sheet (canonical)

**Prepared:** 7 December 2026, for v0.9.3. **Decided by:** the project lead (Lakshan G A). Recommendations are suggestions, not decisions.

## Why this sheet exists

Three older documents gave the IDs `C01`–`C10` **different meanings**:

| Document | `C04` means | `C09` means |
|---|---|---|
| `app/DECISION_REGISTER.md` | Whole-packet vs. simulation | Credential lifecycle |
| `app/SEMANTIC_DECISION_REGISTER.md` | Local authentication + packet defaults | Exact allocation + credential rotation |
| `app/SEMANTIC_DECISION_CROSSWALK.md` | Packet requirements & simulation opening | Credential lifecycle |

Approving "C04" could therefore approve two different things. This sheet gives every topic a **unique `D` number keyed by meaning** and lists every old ID that maps to it. It covers all 26 `PENDING_PROJECT_LEAD_DECISION` items in `app/GATE_V07_91_REQUIREMENT_MATRIX.md`, plus `MATH-02` and the open Astra/security proposals. From now on, use only the `D` numbers.

## How to use it

1. Read each row's recommendation.
2. Tick **Accept** or **Change** (write what you want instead).
3. Send the ticked sheet back. Accepted items that need no code change are recorded immediately; items marked *code change* are implemented and re-verified on your Mac.

**Suggested for the RIDE demo:** accepting every recommendation keeps the app as it is today (safe, synthetic, fail-closed). The only code change is D15 (launcher token expiry), plus D22 and D23 if your faculty mentor approves the Wilson correction.

---

## A. Competition

| D | Topic (old IDs) | Today | Recommendation | Code change? | Decision |
|---|---|---|---|---|---|
| D01 | Entry rules and deadline (`C01` register, `C01` crosswalk) | Internal plan: 31 Dec 2026 | Email the organiser (draft in `EMAIL_TO_ORGANISER.md`) and treat 31 Dec as provisional until they reply | No | ☐ Accept ☐ Change: ____ |
| D02 | What the entry claims (`EXT-03`) | Nothing claimed | Claim only what is verified: offline prototype on synthetic data, 18/18 suites and 24/24 browser tests on the owner laptop, no field validation yet | No | ☐ Accept ☐ Change: ____ |

## B. Lending and repayment

| D | Topic (old IDs) | Today | Recommendation | Code change? | Decision |
|---|---|---|---|---|---|
| D03 | Return multiplier and waiver authority (`C02` all) | Synthetic default: twice the issued amount is due; waivers need a reason and are audited | Keep 2× as a clearly labelled synthetic example; each real bank sets its own value later | No | ☐ Accept ☐ Change: ____ |
| D04 | When returned seed counts as repaid (`C05` all, `IA-07`) | Ordinary returns route refuses (`422 UNAPPROVED_POLICY_C05`); tested design exists separately | Credit a return only after it passes a quality test. Keep the route switched off for the demo; switch it on after a coordinator confirms the rule | No (for now) | ☐ Accept ☐ Change: ____ |
| D05 | Fractional repayment (`P-TERMS`) | Only whole grams; fractional terms rejected | Keep whole grams and keep rejecting terms that would need fractions | No | ☐ Accept ☐ Change: ____ |

## C. Seed quality

| D | Topic (old IDs) | Today | Recommendation | Code change? | Decision |
|---|---|---|---|---|---|
| D06 | Germination pass mark and test age (`C03` all) | Provisional 75% in synthetic data | Keep 75% labelled "provisional". Ask an agronomist for the paddy value from the Indian Minimum Seed Certification Standards and a maximum test age, then update the data (not the code) | No | ☐ Accept ☐ Change: ____ |

## D. Packets and simulation

| D | Topic (old IDs) | Today | Recommendation | Code change? | Decision |
|---|---|---|---|---|---|
| D07 | Whole-packet default vs. shortage simulation (`C04` register, `C04` crosswalk) | Whole packets by default; the simulation refuses packet varieties (`422`); the `m1-nonpacket-demo` profile shows it working | Keep it. Demo the simulation with the `m1-nonpacket-demo` profile and say why | No | ☐ Accept ☐ Change: ____ |
| D08 | Seed in transit at the start of a simulation (`C08` register) | Must be `false` | Keep `false` until a real bank describes how in-transit seed is tracked | No | ☐ Accept ☐ Change: ____ |

## E. Allocation and fairness

| D | Topic (old IDs) | Today | Recommendation | Code change? | Decision |
|---|---|---|---|---|---|
| D09 | Fairness across partial deliveries (`C06` register/crosswalk, `P-FAIR`, `IA-08`) | Off in normal use; tested design exists separately | Keep off for the demo; revisit after coordinator feedback | No | ☐ Accept ☐ Change: ____ |
| D10 | Exact whole-gram allocation (`C09` semantic) | Enforced | Approve as is | No | ☐ Accept ☐ Change: ____ |
| D11 | Allocation explanations (`C08` semantic) | 14 explanation parameters shown | Approve as is | No | ☐ Accept ☐ Change: ____ |
| D12 | Human approval before seed is issued (`C06` semantic, `APPLIED_PROPOSAL_CONFLICT`) | Coordinator must confirm; a second approval of the same draft returns `409` | Approve as is | No | ☐ Accept ☐ Change: ____ |
| D13 | API surface (`C01` semantic) | 47 local routes | Approve as is for the demo | No | ☐ Accept ☐ Change: ____ |

## F. Planting and regeneration

| D | Topic (old IDs) | Today | Recommendation | Code change? | Decision |
|---|---|---|---|---|---|
| D14 | Planting windows and zero-day rule (`C07` register/crosswalk, `P-WINDOW`) | Synthetic seasons; a window must have more than 0 days left | Keep. Add real Tamil Nadu sowing calendars (for example Kuruvai, Samba, Thaladi) only with an agronomist | No | ☐ Accept ☐ Change: ____ |

## G. Security

| D | Topic (old IDs) | Today | Recommendation | Code change? | Decision |
|---|---|---|---|---|---|
| D15 | Launcher token expiry (`SEC-02_LAUNCHER_TTL`) | Implemented but switched off: the one-time token never expires | **Switch on a 300-second expiry by default.** Low risk, already tested as opt-in | **Yes** (default value) | ☐ Accept ☐ Change: ____ |
| D16 | Role credentials after restart (`C09` register/crosswalk, `C04` semantic, finding S2) | Set again after every restart; the first person with the launcher token sets them | Keep for the synthetic demo. Before any real data: store salted credential hashes in the data folder | No (for now) | ☐ Accept ☐ Change: ____ |
| D17 | Backup encryption and key custody (`DB-05`, `P-KEY`, `SEC-BK-KEY`, finding S5) | Backups unencrypted and labelled | Keep for synthetic data and store backups on an encrypted disk (FileVault). Require encrypted backups before any real data | No (for now) | ☐ Accept ☐ Change: ____ |

## H. Backup, restore and schema

| D | Topic (old IDs) | Today | Recommendation | Code change? | Decision |
|---|---|---|---|---|---|
| D18 | Backup retention (`DB-01`) | Timestamped, hash-checked backups; no retention rule | Keep the last 10 backups plus one per week; write it in the admin guide | No (procedure) | ☐ Accept ☐ Change: ____ |
| D19 | Who may restore (`DB-02`) | Administrator only, with an explicit overwrite confirmation | Approve as is | No | ☐ Accept ☐ Change: ____ |
| D20 | Failed restore (`DB-03`) | Safety backup first; automatic rollback | Approve as is | No | ☐ Accept ☐ Change: ____ |
| D21 | Failed-harvest schema migration (`DB-04`, `P-MIGRATION`, `MIG-OA-G01`) | Opt-in candidate; schema `0.2.1` stays default | Keep `0.2.1` for the demo; adopt after a coordinator confirms failed harvests must be recorded | No | ☐ Accept ☐ Change: ____ |

## I. Mathematics

| D | Topic (old IDs) | Today | Recommendation | Code change? | Decision |
|---|---|---|---|---|---|
| D22 | Wilson interval correction (`MATH-02`, `WILSON_AUTHORITY`) | Pinned engine `1.0.0-review` passes 60/75 boundary checks; proposed `1.0.1-review` passes 75/75 and all 64 bridge tests | Ask a faculty mentor to review the proposal (`app/proposals/VithaiGuard_Astra_1.0.1-review_Adoption_Proposal/`). Adopt if they agree; otherwise keep 1.0.0 and state the limitation | **Yes, if adopted** | ☐ Accept ☐ Change: ____ |
| D23 | Old drafts after an engine rollback (`WILSON_ROLLBACK_DRAFT_REVIVAL`) | Not decided | Require re-drafting: drafts made under one engine version are never revived under another | Yes, only with D22 | ☐ Accept ☐ Change: ____ |
| D24 | Loss-only reversal rule (`DOMAIN_CORRECTION_SCOPE`) | Off | Keep off | No | ☐ Accept ☐ Change: ____ |
| D25 | Scientific holdout seeds 1000–1099 (`EXT-01`, `EVALUATION_CUSTODY`) | Untouched | Keep untouched until a final evaluation with an independent reviewer | No | ☐ Accept ☐ Change: ____ |

## J. Data, language and release

| D | Topic (old IDs) | Today | Recommendation | Code change? | Decision |
|---|---|---|---|---|---|
| D26 | Synthetic-only operation and moving to real data (`C07` semantic, `EXT-04`) | Synthetic only; banner on every screen | Stay synthetic for RIDE. Real data only with written consent and the D16/D17 protections | No | ☐ Accept ☐ Change: ____ |
| D27 | Talking to a real seed bank (`EXT-02`) | No outreach | **Approve one interview** using `SEED_BANK_INTERVIEW_GUIDE.md` (no personal data collected) | No | ☐ Accept ☐ Change: ____ |
| D28 | Tamil glossary sign-off (`C10` all) | 25 `[VERIFY]` entries + 41 new labels unreviewed | Send `TAMIL_REVIEW_REQUEST.md` to a reviewer; apply their corrections | Text only | ☐ Accept ☐ Change: ____ |
| D29 | Versioned engine snapshot (`C10` semantic) | Every result records engine version and input digest | Approve as is | No | ☐ Accept ☐ Change: ____ |
| D30 | Specification freeze (`P-FREEZE`, `FREEZE`) | Not frozen | Freeze features at v0.9.3 (plus accepted changes) on 20 Dec 2026; after that only fixes | No | ☐ Accept ☐ Change: ____ |
| D31 | Release authorization (`EXT-05`) | No release authorized | Authorize a **competition demo release on synthetic data only**; production use stays unauthorized | No | ☐ Accept ☐ Change: ____ |

---

## Mapping check

All 26 matrix items are covered: `C01`→D01/D13, `C02`→D03, `C03`→D06, `C04`→D07/D16, `C05`→D04, `C06`→D09/D12, `C07`→D14/D26, `C08`→D08/D11, `C09`→D10/D16, `C10`→D28/D29, `DB-01`→D18, `DB-02`→D19, `DB-03`→D20, `DB-04`→D21, `DB-05`→D17, `P-FAIR`→D09, `P-TERMS`→D05, `P-WINDOW`→D14, `P-KEY`→D17, `P-MIGRATION`→D21, `P-FREEZE`→D30, `EXT-01`→D25, `EXT-02`→D27, `EXT-03`→D02, `EXT-04`→D26, `EXT-05`→D31. Additional: `MATH-02`→D22, `SEC-02_LAUNCHER_TTL`→D15, `WILSON_ROLLBACK_DRAFT_REVIVAL`→D23, `DOMAIN_CORRECTION_SCOPE`→D24, `EVALUATION_CUSTODY`→D25.
