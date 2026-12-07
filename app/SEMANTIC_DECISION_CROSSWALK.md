# VithaiGuard v0.8.0 — Master Semantic Decision Crosswalk

> **Superseded for decisions (7 Dec 2026):** this document numbers `C01`–`C10` differently from the other two registers. Use the canonical topic-based sheet [`docs/project-lead/DECISIONS.md`](../docs/project-lead/DECISIONS.md) (IDs `D01`–`D31`), which maps every ID here. This file is kept unchanged below as a historical record.

> **Governance Rule:** Decisions are tracked by **semantic scope**, NEVER approved by matching numeric IDs across documents. Every unresolved policy, migration, field, or competition decision remains explicitly `PENDING_PROJECT_LEAD_DECISION`.

| Semantic Decision Topic | Neon Register ID | Independent Brief Topic | Current Implementation Behavior | Status |
|---|---|---|---|---|
| Competition deadline & official eligibility verification | `C01` | Competition Eligibility & Schedule | Planning cutoff Dec 31, 2026 treated as internal; no eligibility claimed | **PENDING_PROJECT_LEAD_DECISION** |
| Repayment multiplier & loan waiver authorization policy | `C02` | Repayment Multiplier & Waiver Rules | Immutable `contractual_due_grams` enforced by DB trigger; waiver requires explicit reason & audit | **PENDING_PROJECT_LEAD_DECISION** |
| Germination threshold & expiry quality defaults | `C03` | Germination Thresholds & Quality Defaults | Provisional 75% pass threshold in synthetic fixtures; untested/failed lots held | **PENDING_PROJECT_LEAD_DECISION** |
| Whole-packet enforcement & simulation horizon defaults | `C04` | Packet Requirements & Simulation Opening | Whole-packet toggle supported in DDL; Astra M2/M3 unchanged | **PENDING_PROJECT_LEAD_DECISION** |
| Quality-accepted delayed return settlement | `C05` | Quality-Accepted Return Settlement (`IA-07`) | Ordinary `/v1/returns` fail-closed `422`; isolated synthetic proof passes (`P07`/`P08` closed) | **PENDING_PROJECT_LEAD_DECISION** |
| Cumulative partial allocation fairness denominator | `C06` (`B-PART`) | Cumulative Fairness (`IA-08`) | Ordinary `IA-08` remains `BLOCKED`; isolated synthetic proof passes (`P10` closed) | **PENDING_PROJECT_LEAD_DECISION** |
| Regional planting windows & conservation calendars | `C07` | Planting Windows | Synthetic season fixtures only; no regional agronomic lock-in | **PENDING_PROJECT_LEAD_DECISION** |
| Opening in-transit stock & historical receipts | `C08` | Unsupported Simulation Opening Conditions | TPL-08 historical reconciliation strictly read-only (`P06` closed) | **PENDING_PROJECT_LEAD_DECISION** |
| Localhost credential lifecycle & rotation policy | `C09` | Credential Lifecycle | Single-use launcher token + PIN/passphrase unlock; no hardcoded production credentials | **PENDING_PROJECT_LEAD_DECISION** |
| Tamil agricultural glossary validation & field authorization | `C10` | Field Validation & Glossary Sign-off | **25 `[VERIFY]` flags** preserved (reconciled from earlier 19-term count); zero external outreach | **PENDING_PROJECT_LEAD_DECISION** |
| Rollback-safe OA-G01 post-sow failed harvest migration | `MIG-OA-G01` | Migration Adoption (`0.2.2-candidate-oa-g01`) | Isolated opt-in candidate migration only; unmigrated `0.2.1` remains default | **PENDING_PROJECT_LEAD_DECISION** |
| Backup encryption & key management | `SEC-BK-KEY` | Backup Key Management | Unencrypted synthetic backups explicitly labeled; no key-management approval implied | **PENDING_PROJECT_LEAD_DECISION** |
| Master Specification Freeze & Production Release | `FREEZE` | Master Specification Freeze | Strictly unauthorized; isolated synthetic candidate only | **PENDING_PROJECT_LEAD_DECISION** |
