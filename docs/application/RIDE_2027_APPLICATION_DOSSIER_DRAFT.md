# VithaiGuard — RIDE 2027 Application Dossier (Draft)

**Status:** Draft for the project lead's review. Not submitted.
**Prepared:** 7 December 2026. Updated for the v0.9.3 candidate (verified on the owner laptop).

> **Before using this draft:** the detailed RIDE 2027 entry form, rubric, word limits, eligibility and team rules have not been obtained. The public listing by TNECFWA with RuTAG, IIT Madras gives an entry deadline of 31 December 2026 and the email tnecfwa@gmail.com ([tnecfwa.org](https://tnecfwa.org/)). Confirm the format with the organiser before trimming this text. Sections are written to be cut to fit.
>
> **Fill in:** team members, institution, faculty mentor and contact details. None are stated here because none were verified.
>
> **AI assistance:** if the form asks about AI use, answer it truthfully. The software was built with substantial AI-assisted development coordinated by the project lead.

---

## 0. Ready-to-paste short versions

**One line (about 20 words):** VithaiGuard is a free, offline, Tamil-first tool that helps community seed banks track seed exactly and share scarce seed fairly.

**Elevator pitch (about 60 words):** Community seed banks protect traditional varieties, but coordinators manage stock, loans and shortages from notebooks. VithaiGuard runs on one ordinary laptop with no internet. It keeps an exact, tamper-evident ledger in Tamil and English, warns of shortages a season ahead, and proposes a fair, reserve-safe allocation that a coordinator approves. It is open source under the MIT licence.

## 1. Executive summary

Community seed banks lend seed to farmers and expect a larger quantity back after harvest. A coordinator has to know at the same time what seed is physically on the shelf, what is owed, what must stay in reserve, and whether there will be enough next season.

VithaiGuard is an offline, Tamil/English decision-support tool for these coordinators. It keeps physical stock and outstanding loan obligations as separate quantities in an auditable ledger. It estimates multi-season shortage risk under stated scenarios, proposes reserve-protecting allocations with explicit fairness rules, and shortlists varieties for regeneration.

**Current stage:** a working, open-source (MIT) software candidate on synthetic data only. On the owner laptop (7 Dec 2026) all 18 backend and engine test suites and all 24 real-browser acceptance tests pass, and dependency audits report no known vulnerabilities. Policy decisions, Tamil terminology review and field validation are still outstanding.

## 2. Problem statement

A seed bank coordinator typically faces four linked questions:

1. **Visibility:** how much seed of each variety is physically present, how much passes quality tests, and how much is already promised?
2. **Obligations:** how much is owed back, on what terms, and when? Expected returns are not seed in the store.
3. **Uncertainty:** returns, losses and demand vary between seasons, so a shortage can appear a season or two later.
4. **Allocation:** when requests exceed what can safely be issued, who receives how much, and how is the reserve protected?

Paper registers or spreadsheets can record transactions, but they do not separate physical from promised stock, test shortage risk, or explain an allocation.

*Evidence to add:* sources on community seed bank practice in Tamil Nadu, and any coordinator interviews. No interviews or field data have been collected so far, and none are claimed.

## 3. Proposed solution: what exists now

| Capability | Implemented in v0.9.1 | Verification status |
|---|---|---|
| Seed lots, receipts, quality tests, stock adjustments with audit trail | Yes | Backend suites report PASS (historical); adjustment idempotency 30/30 (historical) |
| Loans with contractual return terms, kept separate from physical stock | Yes | Ordinary return settlement fails closed pending policy C05 |
| Multi-season shortage simulation (M1) | Yes | Engine tests 64/64 (rerun 7 Dec); Wilson interval correction proposed, not adopted |
| Reserve-aware allocation (M2) and reserve accounting (M3) | Yes | Engine tests 64/64; 650 brute-force optimality comparisons (7 Dec) |
| Regeneration shortlist (M4) | Yes | Engine tests 64/64 |
| CSV/XLSX import and export (8 templates) | Yes | Historical PASS |
| Backup, restore, restart recovery | Yes | Historical PASS; encryption pending |
| Tamil/English interface | Yes | 244/244 keys match; 25 Tamil terms flagged for expert review |
| Offline local operation | Yes, runs on `127.0.0.1` with no internet | Historical offline audit; owner-device test pending |
| Browser acceptance of the compiled React UI | 12 end-to-end scenarios × 2 demo profiles | **24/24 PASS** on the owner laptop (v0.9.2 and v0.9.3) |
| Security hardening (v0.9.2) | Security headers and CSP, brute-force lockout window, 64-bit IDs, SQL-injection guard test, crafted-backup rejection | PASS on the owner laptop, including live SQL-injection payloads; pip-audit and npm audit clean |
| Redesigned interface (v0.9.3) | Sidebar "Vithai Intelligence" dashboard with forecast, scenario comparison, reserve gauge and insights from real data; phone layout | 24/24 browser tests PASS; live screenshots in `docs/screenshots/app/` |

## 4. Technical approach and novelty

- **Physical versus promised stock.** Mass is stored as exact integer grams. Expected returns never enter the physical balance, and returns are credited only after acceptance.
- **Shortage risk under uncertainty (M1).** Seeded Monte Carlo over discrete scenario states. It reports per-season shortage frequency, the probability of any shortage over the horizon with a Wilson 95% interval, and mean unmet demand. Results are reproducible from the seed and input digest.
- **Fair, reserve-safe allocation (M2, M3).** The reserve is deducted before any allocation. Allocation is either proportional (largest remainder) or exact discrete max-min: maximise the smallest fulfilment ratio, then total issued. It respects whole packets and minimum quantities, and returns INFEASIBLE with reasons rather than silently relaxing a constraint.
- **Regeneration shortlist (M4).** Urgency from low stock, planting window, backup availability and local rarity. Lots with uncertain quality go to review.
- **Auditability.** A hash-chained audit log, idempotent writes, and a human approval step before any recommendation changes stock.

*Novelty:* no prior-work review has been completed, so these features should be presented as the project's engineering contribution, not as globally new.

## 4a. Fit with RuTAG and RIDE priorities

RuTAG describes its work as demand-driven science and technology for rural communities, delivered with NGOs and self-help groups, with an emphasis on sustainability and adoption ([Office of the PSA: RuTAG](https://psa.gov.in/rutag)). VithaiGuard is designed around the same tests:

| Priority | How VithaiGuard addresses it | What still has to be shown |
|---|---|---|
| Demand-driven | Built around four questions coordinators face: stock, obligations, uncertainty, allocation | Interviews or feedback from at least one real seed bank |
| Affordable | Runs on an existing laptop; no internet, cloud account, licence fee or recurring cost | Test on a low-cost Windows laptop as well as the Mac |
| Local language and low literacy barrier | Tamil-first interface, bundled Tamil font, plain-language explanations of every allocation | Tamil agronomy review of 25 flagged terms; usability test with a coordinator |
| Sustainable and adoptable | MIT open source, so any seed bank, NGO or college can use, translate or extend it without permission or fees; CSV/XLSX templates for moving off paper | A named partner willing to pilot |
| Safe for communities | Synthetic data only until consent and data-protection rules are agreed; human approval before any stock change | Consent form and data-handling plan for a pilot |

## 5. Methodology

1. Problem framing from the project brief (3 Dec 2026).
2. A written mathematical contract (`app/engine/bridge_v04/upstream/astra/MATHEMATICAL_CONTRACTS.md`) before implementation.
3. Implementation behind a versioned bridge, with the engine kept byte-identical and checked by manifest.
4. Verification with unit, integration, HTTP journey, recovery and property tests. Scientific holdout seeds 1000–1099 are reserved and untouched.
5. **Planned:** browser acceptance on the target laptop, coordinator review, Tamil agronomy review, then a supervised pilot.

## 6. Architecture and technology

React/TypeScript UI (plus a static fallback) → FastAPI on `127.0.0.1` → SQLite ledger (integer grams, triggers, hash-chained audit) → Integration Bridge v0.4 → Astra reference engine `1.0.0-review` (M1–M4). Python 3.11+, Node 20+. Noto Sans Tamil is bundled under the OFL licence.

## 7. Progress evidence

| Measure | Result | Date / source |
|---|---|---|
| Release gate (91 items) | 57 PASS, 26 awaiting project-lead decision, 8 partial or blocked | v0.8.7 matrix |
| Engine manifest and unit tests | 56/56, 64/64 | Rerun 7 Dec 2026 |
| Engine property checks | 4/4 tests; 650 optimality comparisons | Added 7 Dec 2026 |
| Browser test discovery | 24/24 cases (12 per profile) | 7 Dec 2026, after the v0.9.1 fix |
| Frontend type check, unit tests, build | Passed | Owner laptop, 7 Dec 2026 |
| Backend, engine, security, localisation suites | 18/18 | Owner laptop, 7 Dec 2026 |
| Real-browser acceptance (2 profiles) | 24/24 | Owner laptop, 7 Dec 2026 |
| Dependency vulnerabilities | 0 known (pip-audit, npm audit) | Owner laptop, 7 Dec 2026 |

## 8. Expected impact

If validated, coordinators could see true available stock at a glance, spot shortages before the sowing season, and justify allocation decisions to members. These are **intended** benefits. No impact has been measured.

**How impact would be measured in a pilot (proposed):**

| Measure | Before (paper or spreadsheet) | With VithaiGuard |
|---|---|---|
| Time to answer "how much eligible seed of variety X do we have?" | Measure at baseline | Measure after 4 weeks |
| Stock discrepancies found at a physical recount | Measure at baseline | Measure at the next recount |
| Varieties identified as needing regeneration before the sowing window | Count | Count |
| Members who say the allocation was explained clearly (short survey) | n/a | Survey after one distribution round |

## 9. Feasibility and scalability

It runs on one laptop without internet, and needs no cloud account or recurring cost. Data entry is manual or by CSV/XLSX template. Scaling to several banks or devices would need a synchronisation design, which is not built.

## 10. Limitations and validation roadmap

- Synthetic data only; no real seed-bank records, interviews or field trials.
- 26 policy decisions are open (consolidated into 31 topics in `docs/project-lead/DECISIONS.md`), including return settlement, fairness across partial deliveries, planting windows and backup encryption.
- 25 Tamil entries flagged `[VERIFY]` (15 of them engine messages with no real Tamil yet) and 41 new dashboard labels need expert review (`docs/project-lead/TAMIL_REVIEW_REQUEST.md`).
- Model parameters (loss, return and acceptance rates) are scenario inputs, not calibrated values.
- Single device only; no multi-device sync.
- Role credentials reset on restart and backups are unencrypted; both need a decision before real data is stored.

## 11. Roadmap to the deadline (proposed)

| By | Milestone |
|---|---|
| 9 Dec | Email the organiser to confirm the entry format, eligibility and team rules |
| 15 Dec | Contact one community seed bank or seed-saving NGO in Tamil Nadu for a 30-minute feedback call (highest-value step for a demand-driven entry) |
| 18 Dec | Decide the policies needed for the demo; record the others as postponed |
| 20 Dec | Tamil terminology review; faculty review of the maths summary |
| 26 Dec | Code freeze; 2–3 minute demo video (problem, live demo in Tamil, fair allocation, offline) |
| 31 Dec | Submission |

**What would strengthen the entry most, in order:** (1) real feedback from a seed bank coordinator, even one conversation, quoted with permission; (2) a short demo video of the running app in Tamil; (3) a faculty mentor's review of the maths; (4) a faculty review of the Wilson correction (D22). The full verification run on the owner laptop is done.
