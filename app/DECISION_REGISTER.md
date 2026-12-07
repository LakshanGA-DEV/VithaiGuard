# VithaiGuard — Project Lead Decision Register (`C01`–`C10` & Governance Blockers)

> **Superseded for decisions (7 Dec 2026):** this document numbers `C01`–`C10` differently from the other two registers. Use the canonical topic-based sheet [`docs/project-lead/DECISIONS.md`](../docs/project-lead/DECISIONS.md) (IDs `D01`–`D31`), which maps every ID here. This file is kept unchanged below as a historical record.

**Important:** No unapproved policy has been silently activated. All items below remain **PENDING_PROJECT_LEAD_APPROVAL**.

| ID | Policy / Contract Decision | Current Candidate Behavior (Fail-Closed) | Impacted Journeys / Routes | Status |
| :--- | :--- | :--- | :--- | :--- |
| **C01** | Official RIDE 2027 competition submission deadline & deliverables checklist confirmation | Internal planning cutoff Dec 31, 2026 only | Release schedule | `PENDING_PROJECT_LEAD_APPROVAL` |
| **C02** | Operational return multiplier & default waiver authority limits | Stored in `bank_policies`; immutable once loan issued (`IA-L05`) | `/v1/planning/allocation/*/approve` | `PENDING_PROJECT_LEAD_APPROVAL` |
| **C03** | Minimum germination ratio & maximum quality-test age defaults per Tamil Nadu crop | Enforced via `conservation_criteria` rows | `v_lot_physical_balances`, `/v1/tests` | `PENDING_PROJECT_LEAD_APPROVAL` |
| **C04** | Whole-packet enforcement vs. aggregate M3 simulation reconciliation | M3 rejects `enforce_whole_packets=1` with `422 SIMULATION_REJECTED` | `/v1/planning/simulation/preview` | `PENDING_PROJECT_LEAD_APPROVAL` |
| **C05** | Return settlement credit timing (immediate vs. delayed post-quarantine quality pass) | `/v1/returns` fails closed with `422 UNAPPROVED_POLICY_C05`; isolated proof in `bridge_v04/c05_candidate/` | `IA-07`, `/v1/returns` | `PENDING_PROJECT_LEAD_APPROVAL` |
| **C06** | Partial-request continuation & cumulative fairness denominator (`B-PART`) | Disabled in operational routes; isolated proof in `bridge_v04/partial_candidate/` | `IA-08` | `PENDING_PROJECT_LEAD_APPROVAL` |
| **C07** | Zero-day planting window convention (`B-PLOT`) & net plot slot definition | Rejected (`windowDaysRemaining > 0` required) | `/v1/planning/conservation/preview` | `PENDING_PROJECT_LEAD_APPROVAL` |
| **C08** | Opening-transit & pending-receipt projection rules for multi-season M3 | Requires `openingReceiptsInTransit: false` | `/v1/planning/simulation/preview` | `PENDING_PROJECT_LEAD_APPROVAL` |
| **C09** | Coordinator & Administrator credential lifecycle / OS keychain integration (`B-SEC`) | Runtime-configured credentials only; zero hardcoded defaults | `/v1/auth/unlock`, `/v1/auth/bootstrap-credentials` | `PENDING_PROJECT_LEAD_APPROVAL` |
| **C10** | Native Tamil agricultural glossary sign-off (`19` `[VERIFY]` terms) & real-data pilot authorization (`B-FIELD`) | Synthetic-only candidate (`SYNTHETIC_ISOLATED`); no external outreach | `localization/ta.json` | `PENDING_PROJECT_LEAD_APPROVAL` |
