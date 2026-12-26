/**
 * Persistent logical transaction identity & immutable dispatched payload storage for stock adjustments (IA-N02).
 *
 * Security & durability contract:
 * - NEVER stores authentication credentials, launcher tokens, cookies, or CSRF secrets.
 * - Scoped strictly to (bankId, workspaceEpoch, role, actorId, demoProfile) so restored/replaced databases
 *   and distinct actor/profile contexts never collide.
 * - FAILS CLOSED (throws PendingIdentityStorageError) when:
 *   1. Durable storage is unavailable or write throws;
 *   2. Exact read-back equality fails (`store.getItem(key) !== serialized`);
 *   3. Storage read fails (`getItem` throws) or persisted pending state is corrupted/malformed JSON.
 * - Supports dependency injection of `StorageLike` for pure Node Vitest unit testing without jsdom.
 */

export interface StorageLike {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
  removeItem(key: string): void;
  key(index: number): string | null;
  readonly length: number;
}

export class PendingIdentityStorageError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "PendingIdentityStorageError";
  }
}

export type AdjustmentOpStatus =
  | "idle"
  | "in_flight"
  | "ambiguous_pending_reconcile"
  | "committed"
  | "conflict_409"
  | "rejected";

const VALID_STATUSES: ReadonlySet<string> = new Set([
  "idle",
  "in_flight",
  "ambiguous_pending_reconcile",
  "committed",
  "conflict_409",
  "rejected",
]);

export interface AdjustmentDraftPayload {
  seasonId: string;
  lotId: string;
  eventKind: "PHYSICAL_LOSS" | "REVERSAL_CORRECTION";
  grams: string;
  reasonText: string;
  counterEntryMovementId: string;
}

export interface PersistedAdjustmentState {
  idempotencyKey: string;
  payload: AdjustmentDraftPayload;
  /** Immutable canonical payload actually dispatched for in_flight / ambiguous_pending_reconcile. */
  dispatchedPayload: AdjustmentDraftPayload | null;
  status: AdjustmentOpStatus;
  lastReceipt: Record<string, unknown> | null;
  lastError: string | null;
  updatedAtIso: string;
}

export interface AdjustmentScope {
  bankId: string;
  workspaceEpoch: string;
  role: string;
  actorId?: string;
  demoProfile: string;
}

const STORAGE_PREFIX = "vithaiguard:v0.8.8:pending_adjustment:";

export function makeAdjustmentStorageKey(scope: AdjustmentScope): string {
  const actorPart = scope.actorId ? `:${scope.actorId}` : "";
  return `${STORAGE_PREFIX}${scope.bankId || "bank-1"}:${scope.workspaceEpoch || "ep0"}:${scope.role || "anon"}${actorPart}:${scope.demoProfile || "default"}`;
}

export function generateLogicalAdjustmentKey(): string {
  const rand = Math.floor(Math.random() * 1_000_000)
    .toString(36)
    .padStart(4, "0");
  return `ui-adj-${Date.now()}-${rand}`;
}

export function createFreshAdjustmentState(
  defaults?: Partial<AdjustmentDraftPayload>
): PersistedAdjustmentState {
  return {
    idempotencyKey: generateLogicalAdjustmentKey(),
    payload: {
      seasonId: defaults?.seasonId ?? "",
      lotId: defaults?.lotId ?? "",
      eventKind: defaults?.eventKind ?? "PHYSICAL_LOSS",
      grams: defaults?.grams ?? "50",
      reasonText: defaults?.reasonText ?? "Storage moisture loss",
      counterEntryMovementId: defaults?.counterEntryMovementId ?? "",
    },
    dispatchedPayload: null,
    status: "idle",
    lastReceipt: null,
    lastError: null,
    updatedAtIso: new Date().toISOString(),
  };
}

function resolveStorage(explicit?: StorageLike | null): StorageLike | null {
  if (explicit !== undefined) return explicit;
  try {
    if (typeof window !== "undefined" && window.sessionStorage) {
      return window.sessionStorage;
    }
  } catch {
    return null;
  }
  return null;
}

function sanitizePayload(p: Partial<AdjustmentDraftPayload> | undefined, defaults?: Partial<AdjustmentDraftPayload>): AdjustmentDraftPayload {
  return {
    seasonId: typeof p?.seasonId === "string" ? p.seasonId : defaults?.seasonId ?? "",
    lotId: typeof p?.lotId === "string" ? p.lotId : defaults?.lotId ?? "",
    eventKind: p?.eventKind === "REVERSAL_CORRECTION" ? "REVERSAL_CORRECTION" : "PHYSICAL_LOSS",
    grams: typeof p?.grams === "string" ? p.grams : defaults?.grams ?? "50",
    reasonText: typeof p?.reasonText === "string" ? p.reasonText : defaults?.reasonText ?? "Storage moisture loss",
    counterEntryMovementId: typeof p?.counterEntryMovementId === "string" ? p.counterEntryMovementId : "",
  };
}


function isPayload(value: unknown): value is AdjustmentDraftPayload {
  if (!value || typeof value !== "object" || Array.isArray(value)) return false;
  const p = value as Record<string, unknown>;
  return ["seasonId", "lotId", "grams", "reasonText", "counterEntryMovementId"].every(k => typeof p[k] === "string")
    && (p.eventKind === "PHYSICAL_LOSS" || p.eventKind === "REVERSAL_CORRECTION");
}

// Success must include a movement identity. The caller still checks the full server receipt.
function isMovementReceipt(value: Record<string, unknown> | null): boolean {
  return !!value && typeof value.movementId === "string" && value.movementId.length > 0;
}

export function isUnresolvedAdjustment(status: AdjustmentOpStatus): boolean {
  return status === "in_flight" || status === "ambiguous_pending_reconcile";
}

function validateStored(value: unknown): PersistedAdjustmentState {
  if (!value || typeof value !== "object" || Array.isArray(value)) throw new PendingIdentityStorageError("Unreadable pending adjustment; reconciliation required.");
  const p = value as PersistedAdjustmentState;
  if (typeof p.idempotencyKey !== "string" || !/^[!-~]{1,128}$/.test(p.idempotencyKey)
      || !isPayload(p.payload) || !VALID_STATUSES.has(p.status)
      || !(p.dispatchedPayload === null || isPayload(p.dispatchedPayload))
      || (isUnresolvedAdjustment(p.status) && (!p.dispatchedPayload ||
          JSON.stringify(sanitizePayload(p.payload)) !== JSON.stringify(sanitizePayload(p.dispatchedPayload))))
      || !(p.lastReceipt === null || (typeof p.lastReceipt === "object" && p.lastReceipt && !Array.isArray(p.lastReceipt)))
      || !(p.lastError === null || typeof p.lastError === "string")
      || typeof p.updatedAtIso !== "string" || !Number.isFinite(Date.parse(p.updatedAtIso))) {
    throw new PendingIdentityStorageError("Invalid pending adjustment record; reconciliation required.");
  }
  // Older clients could mark a dispatched operation rejected after a failed replay.
  // Do not assume that outcome proves the original operation was never committed.
  if ((p.status === "rejected" || p.status === "conflict_409") && p.dispatchedPayload) {
    return { ...p, status: "ambiguous_pending_reconcile", payload: p.dispatchedPayload };
  }
  return p;
}

export function loadPendingAdjustment(
  scope: AdjustmentScope,
  defaults?: Partial<AdjustmentDraftPayload>,
  storage?: StorageLike | null
): PersistedAdjustmentState {
  const store = resolveStorage(storage);
  if (!store) throw new PendingIdentityStorageError("Session storage unavailable; reconciliation required.");
  try {
    const raw = store.getItem(makeAdjustmentStorageKey(scope));
    if (raw === null) return createFreshAdjustmentState(defaults);
    return validateStored(JSON.parse(raw));
  } catch (err) {
    if (err instanceof PendingIdentityStorageError) throw err;
    throw new PendingIdentityStorageError("Cannot read pending adjustment; reconcile before any new transaction.");
  }
}

/**
 * Persists logical operation identity and canonical payload.
 * FAILS CLOSED by throwing PendingIdentityStorageError if storage is unavailable or write fails.
 */
export function savePendingAdjustment(
  scope: AdjustmentScope,
  state: PersistedAdjustmentState,
  storage?: StorageLike | null
): void {
  const store = resolveStorage(storage);
  if (!store) {
    throw new PendingIdentityStorageError(
      "Session storage is unavailable; cannot durably preserve logical adjustment identity before dispatch."
    );
  }
  validateStored(state);
  const sanitized: PersistedAdjustmentState = {
    idempotencyKey: state.idempotencyKey,
    payload: sanitizePayload(state.payload),
    dispatchedPayload: state.dispatchedPayload ? sanitizePayload(state.dispatchedPayload) : null,
    status: state.status,
    lastReceipt: state.lastReceipt,
    lastError: state.lastError,
    updatedAtIso: new Date().toISOString(),
  };
  try {
    const key = makeAdjustmentStorageKey(scope);
    const previousRaw = store.getItem(key);
    if (previousRaw !== null) {
      const previous = validateStored(JSON.parse(previousRaw));
      if (isUnresolvedAdjustment(previous.status)) {
        if (!["in_flight", "ambiguous_pending_reconcile", "committed"].includes(state.status)
            || previous.idempotencyKey !== state.idempotencyKey || !state.dispatchedPayload
            || JSON.stringify(sanitizePayload(previous.dispatchedPayload!)) !== JSON.stringify(sanitizePayload(state.dispatchedPayload))
            || JSON.stringify(sanitizePayload(previous.payload)) !== JSON.stringify(sanitizePayload(state.payload))
            || (state.status === "committed" && !isMovementReceipt(state.lastReceipt))) {
          throw new PendingIdentityStorageError("Unresolved dispatched operation cannot be replaced; reconcile the original key.");
        }
      }
    }
    const serialized = JSON.stringify(sanitized);
    store.setItem(key, serialized);
    // Exact read-back, not simply presence.
    if (store.getItem(key) !== serialized) {
      throw new PendingIdentityStorageError("Pending adjustment write could not be read back from storage.");
    }
  } catch (err) {
    if (err instanceof PendingIdentityStorageError) throw err;
    throw new PendingIdentityStorageError(
      `Failed to persist pending adjustment identity: ${err instanceof Error ? err.message : String(err)}`
    );
  }
}

export function clearPendingAdjustment(scope: AdjustmentScope, storage?: StorageLike | null): void {
  const store = resolveStorage(storage);
  if (!store) throw new PendingIdentityStorageError("Session storage unavailable; reconciliation required.");
  try {
    const key = makeAdjustmentStorageKey(scope);
    const raw = store.getItem(key);
    if (raw === null) return;
    const current = validateStored(JSON.parse(raw));
    if (isUnresolvedAdjustment(current.status)) {
      throw new PendingIdentityStorageError("Cannot clear an unresolved dispatched operation.");
    }
    store.removeItem(key);
    if (store.getItem(key) !== null) throw new PendingIdentityStorageError("Pending adjustment clear could not be verified.");
  } catch (err) {
    if (err instanceof PendingIdentityStorageError) throw err;
    throw new PendingIdentityStorageError("Cannot clear unreadable pending adjustment; reconciliation required.");
  }
}

/** Only call after a definitive same-origin response to a first dispatch, never after a retry
 * of an operation whose result was previously ambiguous. Unknown responses stay unresolved. */
export function recordDefinitiveInitialRejection(
  scope: AdjustmentScope,
  inFlight: PersistedAdjustmentState,
  httpStatus: number,
  errorCode: string,
  message: string,
  storage?: StorageLike | null
): PersistedAdjustmentState {
  const definitive = new Set([
    "400:INVALID_IDEMPOTENCY_KEY", "400:DB_INTEGRITY_ERROR",
    "401:UNAUTHENTICATED", "401:SESSION_EXPIRED", "403:CSRF_INVALID", "403:FORBIDDEN_ROLE",
    "422:VALIDATION_ERROR", "422:DISALLOWED_DIRECT_ADJUSTMENT_KIND", "422:REVERSAL_TARGET_NOT_FOUND",
    "422:REVERSAL_REQUIRES_DOMAIN_REVIEW", "422:REVERSAL_SCOPE_MISMATCH",
    "422:REVERSAL_SIGN_INVALID", "422:REVERSAL_EXCEEDS_ORIGINAL_LOSS",
  ]);
  if (!definitive.has(`${httpStatus}:${errorCode}`)) {
    throw new PendingIdentityStorageError("Response does not establish a definitive initial rejection.");
  }
  const store = resolveStorage(storage);
  if (!store) throw new PendingIdentityStorageError("Storage unavailable; preserve original operation.");
  try {
    const key = makeAdjustmentStorageKey(scope);
    const raw = store.getItem(key);
    if (raw === null) throw new PendingIdentityStorageError("Dispatched state missing; reconciliation required.");
    const previous = validateStored(JSON.parse(raw));
    if (previous.status !== "in_flight" || inFlight.status !== "in_flight" ||
        previous.idempotencyKey !== inFlight.idempotencyKey ||
        JSON.stringify(sanitizePayload(previous.payload)) !== JSON.stringify(sanitizePayload(inFlight.payload)) ||
        !previous.dispatchedPayload || !inFlight.dispatchedPayload ||
        JSON.stringify(sanitizePayload(previous.dispatchedPayload)) !== JSON.stringify(sanitizePayload(inFlight.dispatchedPayload))) {
      throw new PendingIdentityStorageError("Cannot resolve a different or already ambiguous operation.");
    }
    const rejected: PersistedAdjustmentState = {
      ...previous, status: "rejected", dispatchedPayload: null, lastReceipt: null,
      lastError: message, updatedAtIso: new Date().toISOString(),
    };
    const serialized = JSON.stringify(rejected);
    store.setItem(key, serialized);
    if (store.getItem(key) !== serialized) throw new PendingIdentityStorageError("Rejection state read-back failed.");
    return rejected;
  } catch (err) {
    if (err instanceof PendingIdentityStorageError) throw err;
    throw new PendingIdentityStorageError("Unable to record definitive rejection; preserve original identity.");
  }
}
