# Reference Material Inventory

**Compiled:** 7 December 2026, for the v0.9.1 work.
Supplied as `VithaiGuard_Claude_Opus_5.5_Execution_Pack.zip` (SHA-256 `6730fbd3771e69eb2b9c5bf2a9bdf08143ed2acbdfde878252592e3a1ffa1506`, 237 entries). The pack itself is **not** committed to this repository; only reviewed project files are.

## Authoritative working version

| Check | Result |
|---|---|
| `02_ORIGINAL_CANDIDATE_ARCHIVE/VithaiGuard_Neon_Final_Convergence_v0.9.0(3).zip` | SHA-256 `adebf097…2f35`, identical to the archive imported on 7 Dec |
| `01_PROJECT_SOURCE/` compared with `app/` on `main` (commit `8e2e747`) | Byte-identical (`diff -rq` found no differences) |
| Conclusion | v0.9.0 at `8e2e747` is the authoritative starting point. v0.9.1 is built from it. |

## Inventory

| Item | Version / date | Purpose | Relevance and handling |
|---|---|---|---|
| `00_START_HERE/CLAUDE_OPUS_5_5_MASTER_EXECUTION_PROMPT.md` | Undated | Task instruction | Differs slightly from the prompt pasted in chat; the chat version was followed |
| `00_START_HERE/MATERIALS_MANIFEST.csv` | — | File list with SHA-256 values | Used for identity checks |
| `01_PROJECT_SOURCE/` | v0.9.0 | Extracted candidate | Identical to `app/` |
| `03_…/VithaiGuard_v089_Consolidated_Release_Readiness_Review.zip` | v0.8.9 | Independent readiness review | Historical evidence; predates v0.9.0 |
| `03_…/VithaiGuard_v089_Durable_Recovery_Assurance.zip` | v0.8.9 | Recovery assurance | Historical evidence |
| `03_…/Astra_Final_Freeze_Assurance_Delta_Input`, `Astra_Mathematical_Freeze_Assurance_v1.4_review`, `Astra_v15_Candidate_Bound_Assurance_Input` | v1.4–v1.5 | Mathematical assurance inputs | Historical; Wilson correction still not adopted |
| `04_…/RIDE_2027_Master_Project_Brief_20261203.txt` | 3 Dec 2026 | Original project brief | Scope source for the dossier |
| `04_…/Astra_Final_Freeze_Handoff_20261205_074722.txt` | 5 Dec 2026 | Maths workstream handoff | Its "approximately 90% developed" is an estimate, not evidence |
| `04_…/Latest_Assurance_Handoff_20261205_094341.txt` | 5 Dec 2026 | Maths assurance handoff | Refers to v0.8.5; superseded by v0.9.0 |
| `04_…/Historical_Owner_and_Freeze_Handoff.md` | v0.8.1 | Owner and freeze steps | Its execution order still applies |
| `04_…/N00_Project_State_and_Manifest.md`, `N17_N21_…Verdict.md` | 3 Dec 2026, provisional | Early design specifications | Planning only; some planned modules (e.g. `react-i18next`, Zod) were not used |
| `04_…/VithaiGuard_Explanation.md` | v0.8.2 era | Short project explanation | Superseded on version facts |
| `04_…/release_evidence_register.csv` | v0.8.5 | Evidence register | Historical |
| `05_…/RIDE_2027_Official_Event_Reference_and_Missing_Requirements.md` | 7 Dec 2026 | Event listing summary | Detailed rules, rubric and form were **not** supplied |

## Conflicts found

| Conflict | Sources | Resolution |
|---|---|---|
| Completion "97%" (ChatGPT) and "approximately 90%" (Astra handoff) | Chat, handoff | The 91-item gate records 57 PASS. Neither percentage is evidence. |
| C01–C10 mean different things in the two registers | `app/DECISION_REGISTER.md` vs `app/SEMANTIC_DECISION_REGISTER.md` | **Resolved 7 Dec 2026:** canonical topic-keyed sheet `docs/project-lead/DECISIONS.md` (D01–D31); see "Resolution" below. |
| Gate matrix labelled v0.8.7 | `app/GATE_V07_91_REQUIREMENT_MATRIX.md` | Still the latest matrix; statuses not re-derived for v0.9.x |
| Evidence cited but absent from the archive (probe scripts, v0.9.0 reversal proposal folder, `approval-delta.json`, `requirements_matrix.json`) | `PROJECT_STATE.md`, registers | Treated as unverified |
| Architecture doc describes `frontend/dist/` | `app/docs/ARCHITECTURE.md` (v0.7.0) | Actual folders are `frontend/dist_react/` (build) and `frontend/static_fallback/` |
| Playwright describe title says v0.8.8 | `frontend/e2e/playwright_acceptance.spec.ts` | Left unchanged, because the owner-host script matches test titles |

## Confidentiality

No credentials or personal data were found in the pack. Test fixtures contain synthetic credentials only.


## Resolution (7 Dec 2026)

The conflicting `C01`–`C10` meanings across `DECISION_REGISTER.md`, `SEMANTIC_DECISION_REGISTER.md` and `SEMANTIC_DECISION_CROSSWALK.md` are resolved by the canonical, topic-keyed sheet `docs/project-lead/DECISIONS.md` (D01–D31). Each old register now carries a pointer to it and is otherwise kept unchanged as history. `app/docs/ARCHITECTURE.md` now names `frontend/dist_react/` and `frontend/static_fallback/` instead of the obsolete `frontend/dist/`.
