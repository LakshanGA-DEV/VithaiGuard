# VithaiGuard Isolated Domain-Linked Reversal Policy Proposal (`v0.8.3`)

- **Policy Status:** `PROPOSED_PENDING_PROJECT_LEAD_APPROVAL` (`enforce_loss_only_reversals=False` by default in maintained `v0.8.3`; NEVER silently activated).
- **Proposed Rule:** Restrict generic `POST /v1/adjustments` (`REVERSAL_CORRECTION`) to target only `PHYSICAL_LOSS` movements. Reversals targeting domain-linked movements (`LOAN_ISSUE`, `DESTRUCTIVE_TEST_SAMPLE`, `REGENERATION_WITHDRAWAL`, `OPENING_BALANCE`, `REGENERATION_HARVEST`, `LOAN_RETURN_RECEIPT`) fail closed with `HTTP 422 REVERSAL_REQUIRES_DOMAIN_REVIEW`.
- **Historical Preservation:** Existing committed rows are never rewritten. `GET /v1/audit/verify` non-destructively reports any pre-existing linked reversals in `historicalLinkedReversalWarnings`.
- **Isolated Control Verification (`evidence/ws2_controls.json`):** 6/6 PASS (physical-loss partial reversal allowed `201`; destructive sample, opening receipt, loan issuance, and regeneration withdrawal reversals blocked `422`; audit consistency and historical reporting verified).
