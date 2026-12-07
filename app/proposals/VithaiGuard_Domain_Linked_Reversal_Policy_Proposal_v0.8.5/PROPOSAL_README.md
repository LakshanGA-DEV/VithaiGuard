# VithaiGuard v0.8.5 — Domain-Safe Accounting Integrity Proposal (`DOMAIN_CORRECTION_SCOPE`)

- **Proposal Semantic ID:** `DOMAIN_CORRECTION_SCOPE` (parent: `RETURN_CREDIT`)
- **Maintained v0.8.5 Default:** `enforce_loss_only_reversals = False` (**NOT ACTIVATED** — pending explicit Project Lead approval)
- **Isolated Verification:** `12/12 PASS (0 FAIL)` (`evidence/WS5_DOMAIN_ACCOUNTING_RESULTS.json`)

## Defect Corrected in v0.8.5 Opt-In Policy
In v0.8.3/v0.8.4, the opt-in `enforce_loss_only_reversals=True` lookup filtered by `AND season_id = ?`, which misclassified `NULL`-season `EXTERNAL_RECEIPT` movements as `REVERSAL_TARGET_NOT_FOUND` rather than `REVERSAL_REQUIRES_DOMAIN_REVIEW`.

In v0.8.5 (`backend/app.py`, gated behind `enforce_loss_only_reversals=True`):
1. Target movement is looked up by immutable `(movement_id, seed_bank_id, lot_id)` first.
2. Disallowed `event_kind` (`OPENING_BALANCE`, `EXTERNAL_RECEIPT` with `NULL` season, `LOAN_ISSUE`, `LOAN_RETURN_RECEIPT`, `DESTRUCTIVE_TEST_SAMPLE`, `REGENERATION_WITHDRAWAL`, `REGENERATION_HARVEST`, `REVERSAL_CORRECTION`) is explicitly rejected with `HTTP 422 REVERSAL_REQUIRES_DOMAIN_REVIEW`.
3. Nullable `season_id` scope mismatch on a valid `PHYSICAL_LOSS` target is explicitly rejected with `HTTP 422 REVERSAL_SCOPE_MISMATCH`.
4. Cumulative reversals exceeding `abs(target.delta_grams)` are rejected with `HTTP 422 REVERSAL_EXCEEDS_ORIGINAL_LOSS`.
5. Non-destructive `historicalLinkedReversalWarnings` in `/v1/audit/verify` remain diagnostic-only and never rewrite historical rows.
6. Every rejected operation leaves the SQLite database byte-identical (verified via full-table SHA-256 fingerprint).
