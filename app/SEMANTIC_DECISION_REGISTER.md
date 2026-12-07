# VithaiGuard v0.9.0 — Semantic Decision Register

> **Superseded for decisions (7 Dec 2026):** this document numbers `C01`–`C10` differently from the other two registers. Use the canonical topic-based sheet [`docs/project-lead/DECISIONS.md`](../docs/project-lead/DECISIONS.md) (IDs `D01`–`D31`), which maps every ID here. This file is kept unchanged below as a historical record.

> **Governance Rule:** Every decision is reconciled **1-to-1 by semantic meaning** against the 91-item release matrix (`GATE_V07_91_REQUIREMENT_MATRIX.md`) and the Astra governance delta (`governance/approval-delta.json`). No decision is auto-approved, no unapproved policy is silently activated, and production release / specification freeze remain unauthorized.

## 1. Pending Project Lead Decisions (26 Entries — Reconciled 1-to-1 with 91-Item Matrix)

| # | Matrix ID | Semantic Scope | Current v0.9.0 Behavior | Status |
|---|---|---|---|---|
| 1 | `C01` | API routes & competition eligibility/schedule | Planning cutoff Dec 31, 2026 treated as internal; no official eligibility claimed | **PENDING_PROJECT_LEAD_DECISION** |
| 2 | `C02` | Reserve policy, repayment multiplier & waiver rules | Immutable `contractual_due_grams` enforced by DB trigger; waivers require explicit reason & audit | **PENDING_PROJECT_LEAD_DECISION** |
| 3 | `C03` | Germination threshold & dated eligibility defaults | Provisional 75% pass threshold in synthetic fixtures; untested/failed lots held | **PENDING_PROJECT_LEAD_DECISION** |
| 4 | `C04` | Local authentication & whole-packet/simulation defaults | Single-use launcher token + runtime credential bootstrap; whole-packet default enforced (`M1 -> 422`), `--demo-profile m1-nonpacket-demo` isolated | **PENDING_PROJECT_LEAD_DECISION** |
| 5 | `C05` | Quality-accepted delayed return settlement (`IA-07`) | Ordinary `/v1/returns` fail-closed `422`; isolated synthetic proof passes (`tests/test_experimental_ia07_ia08.py`) | **PENDING_PROJECT_LEAD_DECISION** |
| 6 | `C06` | Approve-and-apply & cumulative partial fairness (`B-PART` / `IA-08`) | Ordinary `IA-08` remains `BLOCKED`; isolated synthetic proof passes (`tests/test_experimental_ia07_ia08.py`) | **PENDING_PROJECT_LEAD_DECISION** |
| 7 | `C07` | Synthetic isolation & data governance | Strictly isolated synthetic candidate only; zero real farmer PII | **PENDING_PROJECT_LEAD_DECISION** |
| 8 | `C08` | Mathematical explanations & historical reconciliation | 14 explanation parameters verified; `TPL-08` reconciliation strictly read-only | **PENDING_PROJECT_LEAD_DECISION** |
| 9 | `C09` | Exact allocation policy & credential rotation lifecycle | Exact integer-gram allocation enforced; runtime credential lifecycle pending policy sign-off | **PENDING_PROJECT_LEAD_DECISION** |
| 10 | `C10` | Versioned snapshot & Tamil agricultural glossary (`25 [VERIFY]` flags) | All 25 agronomist `[VERIFY]` flags preserved in `localization/ta.json`; zero external outreach | **PENDING_PROJECT_LEAD_DECISION** |
| 11 | `DB-01` | Backup snapshot retention & operational SOP | Collision-safe timestamp+digest backups verified (`REC-03`); SOP pending approval | **PENDING_PROJECT_LEAD_DECISION** |
| 12 | `DB-02` | Live database restore authorization workflow | Guarded administrator restore (`confirmOverwriteLiveDb`) verified (`7/7` recovery) | **PENDING_PROJECT_LEAD_DECISION** |
| 13 | `DB-03` | Restore failure & rollback escalation SOP | Pre-restore safety backup automatic rollback verified (`7/7` recovery) | **PENDING_PROJECT_LEAD_DECISION** |
| 14 | `DB-04` | Schema migration governance (`0.2.1` -> `0.2.2-candidate-oa-g01`) | Opt-in rollback-safe migration only; `0.2.1` remains default | **PENDING_PROJECT_LEAD_DECISION** |
| 15 | `DB-05` | Backup encryption at rest | Unencrypted synthetic backups explicitly labeled; encryption deferred | **PENDING_PROJECT_LEAD_DECISION** |
| 16 | `P-FAIR` | Cumulative fairness denominator policy | Fail-closed in ordinary routes; isolated proof verified | **PENDING_PROJECT_LEAD_DECISION** |
| 17 | `P-TERMS` | Fractional repayment & rounding rules | Integer gram enforcement active; fractional policy pending | **PENDING_PROJECT_LEAD_DECISION** |
| 18 | `P-WINDOW` | Regional planting windows & conservation calendars | Synthetic season fixtures only; no regional agronomic lock-in | **PENDING_PROJECT_LEAD_DECISION** |
| 19 | `P-KEY` | Backup key management & custody | No key-management approval implied | **PENDING_PROJECT_LEAD_DECISION** |
| 20 | `P-MIGRATION` | Failed-harvest schema adoption (`OA-G01`) | Opt-in candidate migration only | **PENDING_PROJECT_LEAD_DECISION** |
| 21 | `P-FREEZE` | Master specification freeze | Strictly unauthorized; isolated synthetic candidate only | **PENDING_PROJECT_LEAD_DECISION** |
| 22 | `EXT-01` | Scientific holdout evaluation (`seeds 1000–1099`) | Reserved holdout seeds `1000`–`1099` strictly untouched | **PENDING_PROJECT_LEAD_DECISION** |
| 23 | `EXT-02` | Coordinator / agronomist field validation | Not started; zero external outreach | **PENDING_PROJECT_LEAD_DECISION** |
| 24 | `EXT-03` | Competition eligibility & submission claims | Not claimed; Project Lead authority only | **PENDING_PROJECT_LEAD_DECISION** |
| 25 | `EXT-04` | Field data transition & claims governance | Strictly synthetic data only; zero real farmer data or field claims | **PENDING_PROJECT_LEAD_DECISION** |
| 26 | `EXT-05` | Production release authorization | Strictly unauthorized; Project Lead retains sole release authority | **PENDING_PROJECT_LEAD_DECISION** |

## 2. Astra Governance Approval-Delta Proposals (6 Entries — Reconciled 1-to-1 by Semantic Meaning, All `PENDING`)

| # | Astra Semantic ID | Parent Semantic ID | Crosswalk to Neon Proposal / Requirement | Current Maintained v0.9.0 Behavior & Explicit Scope | Evidence / Staged Proposal Package | Status |
|---|---|---|---|---|---|---|
| 1 | `WILSON_AUTHORITY` | `VERSIONED_SNAPSHOT` | `PROP-V083-MATH-02` / `MATH-02`, `API-04` | **NOT ACTIVATED** — Pinned Astra `1.0.0-review` (`57/57` Bridge files) remains byte-identical in maintained `v0.9.0`. Exact supplied `Astra_1.0.1-review.zip` (`SHA-256: 5e7cd731ee0022683b6e897bb83f6cd080d8b490c363c744482b37c4abbf446c`) is staged as a review-only adoption proposal recording both wire and build identities. | `proposals/VithaiGuard_Astra_1.0.1-review_Adoption_Proposal/` (`18/18` original, `75/75` Wilson, `64/64` Bridge, parity logs) | **PENDING** |
| 2 | `ADJUSTMENT_RECEIPT` | `ATOMIC_APPROVAL` | `PROP-V083-IA-N02` / `IA-N02`, `DB-01` | **Active on this synthetic candidate** — Actor/bank/operation/key/digest/result committed atomically with physical ledger effect; HTTP `200` replay returns the exact original receipt with zero additional ledger effect (no `idempotentReplay` wrapper field). Formal production sign-off remains pending. | `evidence/INDEPENDENT_PROBE_ADJUSTMENTS_v1_5.json` (`30/30`), `evidence/INDEPENDENT_PROBE_RESTART_v1_5.json` (`5/5`) | **PENDING** |
| 3 | `REQUIRED_ADJUSTMENT_KEY` | `API_CONTRACT` | `PROP-V083-IA-N02` / `IA-N02`, `API-01` | **Active on this synthetic candidate** — `POST /v1/adjustments` requires 1–128 visible ASCII `Idempotency-Key`; React `InventoryWorkspace.tsx` persists the logical-request key across retries/ambiguous errors and exposes an explicit "New Logical Key" control. Formal production sign-off remains pending. | `frontend/src/components/InventoryWorkspace.tsx`, `evidence/INDEPENDENT_PROBE_ADJUSTMENTS_v1_5.json` (`30/30`) | **PENDING** |
| 4 | `DOMAIN_CORRECTION_SCOPE` | `RETURN_CREDIT` | `PROP-V083-WS2` / `IA-N02`, `IA-07`, `DB-01` | **NOT ACTIVATED** (`enforce_loss_only_reversals=False` by default in maintained `v0.9.0`). v0.9.0 fixes the opt-in nullable-season target lookup (`EXTERNAL_RECEIPT` with `season_id IS NULL` now rejects `422 REVERSAL_REQUIRES_DOMAIN_REVIEW`, mismatched season rejects `422 REVERSAL_SCOPE_MISMATCH`) and preserves diagnostic-only `historicalLinkedReversalWarnings`. | `proposals/VithaiGuard_Domain_Linked_Reversal_Policy_Proposal_v0.9.0/` (`12/12` isolated verification PASS, DB fingerprints unchanged) | **PENDING** |
| 5 | `APPLIED_PROPOSAL_CONFLICT` | `ATOMIC_APPROVAL` | `API-03`, `IA-01` | **Active on this synthetic candidate** — Distinct key racing an already-applied draft returns typed `HTTP 409 PROPOSAL_ALREADY_APPLIED` after durable replay lookup; zero-demand policy rejection stays `HTTP 422`. Formal production sign-off remains pending. | `evidence/INDEPENDENT_PROBE_APPROVAL_RACE_v1_6.json` (`6/6`), `frontend/e2e/playwright_acceptance.spec.ts` | **PENDING** |
| 6 | `EVALUATION_CUSTODY` | `SCIENTIFIC_HOLDOUT` | `EXT-01`, `P-FREEZE`, `REL-01` | **NOT ACTIVATED** — Reserved scientific holdout seeds `1000`–`1099` remain strictly untouched; no local JSON self-attestation is treated as independent signer custody, and final evaluation mode remains locked pending Project Lead & independent signer custody transfer. | `GATE_V07_91_REQUIREMENT_MATRIX.md` (`EXT-01`, `P-FREEZE`) | **PENDING** |

## 3. Additional Scoped Operational Security Decisions (Reconciled by Semantic Meaning — Not Additive)

| # | Semantic ID | Parent Requirement | Current Maintained v0.9.0 Behavior & Explicit Scope | Evidence / Staged Proposal Package | Required Approver | Status |
|---|---|---|---|---|---|---|
| 1 | `SEC-02_LAUNCHER_TTL` | `SEC-02` (Single-use launcher token) | **NOT ACTIVATED** (`launcher_token_ttl_seconds=None` by default in maintained `v0.9.0`). Opt-in `--launcher-token-ttl-seconds` supports finite positive lifetime validation, exact `>=` monotonic deadline expiration, and atomic single-use exchange. Recommended `300`-second default requires explicit scoped approval before activation. | `proposals/VithaiGuard_SEC02_Launcher_Token_TTL_Proposal_v0.8.7/`, `tests/verify_v088_execution_controls.py`, `probe_session_ttl.py` (`18/19` default; `TTL-04` unactivated) | Project Lead + Security Reviewer | **PENDING** |
| 2 | `WILSON_ROLLBACK_DRAFT_REVIVAL` | `WILSON_AUTHORITY` / `VERSIONED_SNAPSHOT` | **NOT DECIDED** — Observed rollback behavior revives unapplied old-authority drafts when their original mathematical authority is restored. Project Lead must explicitly choose between retaining observed revival vs mandatory redrafting across authority transitions before `WILSON_AUTHORITY` adoption. | `proposals/VithaiGuard_Astra_1.0.1-review_Adoption_Proposal/PRECONDITIONS_v090_AND_ROLLBACK_POLICY.md`, `probe_upgrade_rollback.py` (`23/23` review-only) | Project Lead + Astra Mathematical Authority | **PENDING** |
