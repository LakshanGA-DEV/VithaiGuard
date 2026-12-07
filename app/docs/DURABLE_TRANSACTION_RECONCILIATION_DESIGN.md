# Durable Transaction Recovery & Browser Lifecycle Boundary Design (v0.9.0)

## 1. Verified Lifecycle Boundaries in Maintained v0.9.0
No unauthorized database migrations or API contract changes were introduced in `v0.9.0`. Within the existing 46-operation OpenAPI contract (`POST /v1/adjustments` with atomic SQLite `idempotency_records` + `sessionStorage` state machine in `frontend/src/utils/adjustmentPersistence.ts`), the following boundaries are verified:

| Lifecycle Boundary | Current Mechanism | Verification Status in v0.9.0 |
|---|---|---|
| Definitive initial rejection (e.g., `HTTP 400/422` before commit) | `recordDefinitiveInitialRejection()` marks rejected only when no prior ambiguous dispatch occurred | **VERIFIED** (`probe_storage.cjs`, `strict_storage.cjs`, `test_v090_transaction_recovery_boundaries.py`) |
| Committed-but-response-lost + later HTTP error (`409`/timeout) | Unresolved `Idempotency-Key` & `dispatchedPayload` remain immutable; later rejection never clears/replaces unresolved key | **VERIFIED** (`26/26` storage/state-machine controls + `probe_adjustment_outcome.py` `5/5`) |
| Browser reload & React workspace remount (same tab/origin) | `sessionStorage` scoped to `(bankId, workspaceEpoch, role, actorId, demoProfile)`; zero credentials or CSRF secrets persisted | **VERIFIED** (standalone `26/26`; full compiled-React Playwright Journey 05 pending owner host) |
| Session expiration & re-authentication | Re-authenticated session replays exact preserved `Idempotency-Key` -> `HTTP 200` exact original receipt, zero duplicate effects | **VERIFIED** (`test_v090_transaction_recovery_boundaries.py`) |
| Server restart & changed localhost port (server-side durability) | SQLite `idempotency_records` survives restart & port change; replaying exact key returns exact `HTTP 200` receipt | **VERIFIED** (`test_v090_transaction_recovery_boundaries.py`) |
| Same-bank database restoration | `workspaceEpoch` incorporates DB inode + `restore_epoch`, isolating pre-restore and post-restore adjustment scopes | **VERIFIED** (`verify_v088_execution_controls.py`, `test_v090_transaction_recovery_boundaries.py`) |
| Corrupted pending storage / failed reads & writes | Fail-closed (`PendingIdentityStorageError`); refuses silent new-key generation or corrupt-record overwrite | **VERIFIED** (`26/26` storage/state-machine controls) |

## 2. Explicit Unsupported Client Boundaries (`sessionStorage` Limitation)
`sessionStorage` does **not** establish cross-browser or cross-origin client durability:
- **Browser tab closure and reopening:** Closing the tab destroys `sessionStorage`; the browser no longer holds the unresolved `Idempotency-Key`.
- **Multiple concurrent tabs:** Each tab maintains an isolated `sessionStorage` partition; an unresolved dispatch in Tab A is invisible to Tab B.
- **Changed browser origin or localhost port:** A new localhost port (`http://127.0.0.1:<new_port>`) is a distinct browser origin with an empty `sessionStorage` partition.

In all three cases, the server's SQLite `idempotency_records` table still holds the authoritative committed receipt, but the client cannot automatically recover the lost `Idempotency-Key` without either operator reconciliation against `/v1/snapshot` / audit history or an approved server-side lookup protocol. **v0.9.0 fails closed and does NOT claim unsupported cross-tab, tab-reopen, or cross-origin browser durability.**

## 3. Minimal Approval-Gated Design for Cross-Tab / Cross-Origin Client Reconciliation (NOT ACTIVATED)
If Project Lead authorizes a future contract extension (beyond the pinned 46-operation OpenAPI surface):
1. **No new DB tables required:** Reuse existing `idempotency_records` (scoped by `seed_bank_id`, `actor_id`, `endpoint = 'POST /v1/adjustments'`).
2. **Read-only authenticated endpoint (requires OpenAPI approval):** `GET /v1/adjustments/recent-receipts?lotId=<id>&limit=10` returning non-secret `{ idempotencyKey, requestHash, createdAtUtc, movementId, deltaGrams, globalRevision }` for the active bank/actor.
3. **Client behavior:** Before dispatching a new adjustment on a fresh tab/origin, the client displays recent committed adjustments for the selected lot so the operator can confirm whether an ambiguous pre-closure dispatch already committed before creating a new logical operation.
4. **Security invariant:** Zero credentials, zero launcher tokens, and zero CSRF secrets are ever persisted in browser storage or returned in receipt lookups.
