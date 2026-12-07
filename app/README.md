# VithaiGuard — Final Maintained Release Candidate (v0.9.0)

**Status / Verdict:** `FUNCTIONAL_CANDIDATE_WITH_EXPLICIT_PLATFORM_OR_POLICY_BLOCKERS`
**Scope:** Isolated synthetic-data offline localhost application candidate (`SYNTHETIC_ISOLATED`). Production deployment, real farmer data, unapproved policy activation (`C01`–`C10`, `B-PART`, WS2 loss-only reversal policy), unapproved engine replacement (`1.0.1-wilson-proposed`), and Master Specification Freeze remain subject to Project Lead / Astra authority approval.

## Key Capabilities & Closures in v0.9.0
- **Byte-Identical Reference Authorities:** Preserves Astra `1.0.0-review` M1–M4 engine and Integration Bridge v0.4 (`56/56` manifest PASS, `57/57` files byte-identical, `64/64` unit tests PASS).
- **WS1 (`IA-N02`) Atomic Persistent Stock-Adjustment Idempotency:** `POST /v1/adjustments` enforces 1–128 visible ASCII `Idempotency-Key` inside the same `BEGIN IMMEDIATE` write transaction as stock movement, revision, and audit entry (`30/30` `probe_adjustments`, `5/5` `probe_restart`, `46/46` OpenAPI parity).
- **WS2 Domain-Linked Accounting Integrity (Non-Destructive + Isolated Proposal):** Maintains `enforce_loss_only_reversals=False` by default, adds non-destructive `historicalLinkedReversalWarnings` in `/v1/audit/verify`, and ships `proposals/VithaiGuard_Domain_Linked_Reversal_Policy_Proposal_v0.8.3/` (`6/6` isolated verification PASS).
- **WS3 (`API-03`) Concurrent Approval Classification:** Returns `HTTP 409 PROPOSAL_ALREADY_APPLIED` on already-applied concurrent allocation approvals without modifying pinned Bridge v0.4 (`6/6` `probe_approval_status` PASS).
- **WS4 (`MATH-02`) Separately Versioned Wilson Proposal:** Keeps pinned `1.0.0-review` untouched in maintained `v0.9.0` and ships `proposals/VithaiGuard_Astra_Wilson_Correction_Proposal_v1.0.1-proposed/` (`75/75` Wilson + `64/64` Bridge + `54/54` Closure PASS in isolation).
- **WS5 Canonical Offline CLI Launcher & Isolated Demo Profiles:** `launcher/start_local.py` supports `--demo-profile {default,m1-nonpacket-demo}`, isolated per-profile data dirs, non-mutating `DEMO_PROFILE_DB_MISMATCH` rejection (exit `2`), occupied-port fallback, and graceful `SIGTERM` (`9/9` real CLI subprocess tests PASS).
- **WS6–WS11 Frontend, Localization, Delivery & Traceability:** Complete 5-workspace React/TS source (`frontend/dist_react` vs `frontend/static_fallback` cleanly separated), strict compiled-React 21-workflow `tests/playwright_acceptance.spec.ts`, `244/244` EN/TA keys (`199/199` React literal keys, `25/25` `[VERIFY]` flags preserved), `docs/MACOS_PACKAGING_AND_UNINSTALL.md` (`sys.executable` frozen-PyInstaller worker-dispatch risk documented), updated `GATE_V07_91_REQUIREMENT_MATRIX.md` (91 items), and `SEMANTIC_DECISION_REGISTER.md`.

See `INSTALL_AND_VERIFY.md`, `PROJECT_STATE.md`, `GATE_V07_91_REQUIREMENT_MATRIX.md`, `SEMANTIC_DECISION_REGISTER.md`, `PLATFORM_MATRIX.md`, `THIRD_PARTY_LICENSES.md`, and `docs/MACOS_PACKAGING_AND_UNINSTALL.md`.
