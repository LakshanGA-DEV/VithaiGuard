# Astra 1.0.1-review Adoption Preconditions (v0.9.0) & Rollback Policy Decision

## 1. Authorization Status
- **Status:** `UNACTIVATED_PENDING_EXPLICIT_SCOPED_WILSON_AUTHORITY_APPROVAL`
- Maintained `v0.9.0` preserves pinned Astra `1.0.0-review` (`57/57` Bridge v0.4 files byte-identical, `56/56` manifest PASS, `64/64` unit tests PASS).
- Proposed distribution archive SHA-256: `5e7cd731ee0022683b6e897bb83f6cd080d8b490c363c744482b37c4abbf446c`
- Proposed mathematical worker source SHA-256: `4e5451613c771466da073e3d85e14476d0b0779e5c48d9508d6fdb9a621087cf`
- Review-only authority assurance package SHA-256: `e08bf5947bab4bfef2cedef157a2ac8e63b3c13044927cce5dbb3e6006f2d0d2`

## 2. Verified Source Preconditions Against Maintained v0.9.0
Every source file targeted by `CHANGESET.json` in `VithaiGuard_v088_Authority_Integration_Assurance.zip` remains byte-identical in `v0.9.0` (`backend/app.py`, `engine/bridge_v04/SHA256SUMS.txt`, `engine/bridge_v04/engine_boundary.py`, `engine/bridge_v04/ledger_bridge.py`, `engine/bridge_v04/upstream/astra/reference_engine/__init__.py`, `engine/bridge_v04/verify_manifest.py`, `frontend/e2e/playwright_acceptance.spec.ts`, `tests/playwright_acceptance.spec.ts`). Only root `SHA256SUMS.txt` differs as expected.

## 3. Authorized Selective Merge Procedure (Execute ONLY After Explicit `WILSON_AUTHORITY` Approval)
1. Start from a clean extraction of maintained `v0.9.0` (do NOT replace the maintained application wholesale with the review-only archive).
2. Apply only the authorized `CHANGESET.json` source delta from `VithaiGuard_v088_Authority_Review_Only_Source.zip` (`a4e656e9d2ea70ce935d6eafef16bc79a8f3df3c586124f24dbe4a43be352ecb`), **omitting `AUTHORITY_REVIEW_ONLY.md`**.
3. Preserve all `v0.9.0` owner-host pipeline files, three-gap fixes, lockfile pins, wire/method identifiers, and historical computational receipts.
4. **Distribution Immutability Rule:** Never execute upstream `engine/bridge_v04/upstream/astra/tests/run.py` inside the installed maintained tree (it mutates `TEST_RESULTS.json`). Always extract the installed distribution into a disposable temporary directory, run `tests/run.py` there, and store fresh evidence externally.
5. Regenerate root `SHA256SUMS.txt` and execute complete impacted regressions (`18/18` math, `75/75` Wilson, `64/64` Bridge, `4/4` golden M1–M4, `23/23` upgrade/rollback, `7/7` authority integrity, `54/54` product closure, `483/483` strict API).

## 4. Explicit Policy Decision Required: Pending Draft Behavior on Authority Rollback
Independent verification (`probe_upgrade_rollback.py`, `23/23` PASS) established that:
- Upgrading from `1.0.0-review` to `1.0.1-review` marks pending old-authority drafts stale (`409`) while preserving committed allocation replay (`200`) and historical metadata.
- Rolling back from `1.0.1-review` to `1.0.0-review` makes an unapplied pending `1.0.0-review` draft actionable again (draft revival) because the active authority once again matches the draft's recorded `engine_source_sha256`.

**Project Lead must explicitly select one option before adoption (neither is silently activated):**
- **Option A — Retain Observed Draft Revival on Rollback:** Pending drafts bound to authority `X` remain actionable whenever active authority equals `X` (including after a rollback to `X`). Requires zero schema change; operator must verify draft currency after rollback.
- **Option B — Mandatory Redrafting Across Any Authority Transition:** Any authority upgrade or rollback permanently invalidates all pre-transition pending drafts (requiring fresh redrafting even after rollback). Requires recording an authority-transition epoch in SQLite (scoped migration approval required) and rejecting pre-transition pending drafts with `409`.
