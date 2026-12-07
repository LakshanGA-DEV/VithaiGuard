import { describe, expect, it } from "vitest";
import {
  PendingIdentityStorageError,
  createFreshAdjustmentState,
  loadPendingAdjustment,
  makeAdjustmentStorageKey,
  savePendingAdjustment,
  type StorageLike,
} from "../utils/adjustmentPersistence";

function createMemoryStorage(): StorageLike {
  const map = new Map<string, string>();
  return {
    getItem: (k) => (map.has(k) ? map.get(k)! : null),
    setItem: (k, v) => {
      map.set(k, v);
    },
    removeItem: (k) => {
      map.delete(k);
    },
    key: (i) => Array.from(map.keys())[i] ?? null,
    get length() {
      return map.size;
    },
  };
}

describe("adjustmentPersistence (Node-safe injected storage double)", () => {
  it("STORAGE-01: persists logical key, immutable dispatchedPayload, and ambiguous reconciliation status without secrets", () => {
    const storage = createMemoryStorage();
    const scope = {
      bankId: "bank-1",
      workspaceEpoch: "2026-12-03T00:00:00Z:ino1:r0",
      role: "administrator",
      actorId: "administrator-local",
      demoProfile: "m1-nonpacket-demo",
    };
    const state = createFreshAdjustmentState({
      seasonId: "sea-1",
      lotId: "lot-1",
      eventKind: "PHYSICAL_LOSS",
      grams: "100",
      reasonText: "Moisture damage",
    });
    state.dispatchedPayload = { ...state.payload };
    state.status = "ambiguous_pending_reconcile";
    state.lastError = "Network timeout";
    savePendingAdjustment(scope, state, storage);

    const reloaded = loadPendingAdjustment(scope, undefined, storage);
    expect(reloaded.idempotencyKey).toBe(state.idempotencyKey);
    expect(reloaded.dispatchedPayload?.grams).toBe("100");
    expect(reloaded.status).toBe("ambiguous_pending_reconcile");

    const raw = storage.getItem(makeAdjustmentStorageKey(scope)) ?? "";
    expect(raw).not.toContain("csrf");
    expect(raw).not.toContain("credential");
    expect(raw).not.toContain("token");
  });

  it("isolates pending operations by bankId, workspaceEpoch, actor role/id, and demoProfile", () => {
    const storage = createMemoryStorage();
    const sDef = { bankId: "bank-1", workspaceEpoch: "ep-1:r0", role: "administrator", actorId: "admin-1", demoProfile: "default" };
    const sNonPkt = { bankId: "bank-1", workspaceEpoch: "ep-1:r0", role: "administrator", actorId: "admin-1", demoProfile: "m1-nonpacket-demo" };
    const sRestored = { bankId: "bank-1", workspaceEpoch: "ep-1:r1", role: "administrator", actorId: "admin-1", demoProfile: "default" };
    const sOtherActor = { bankId: "bank-1", workspaceEpoch: "ep-1:r0", role: "administrator", actorId: "admin-2", demoProfile: "default" };

    const st = createFreshAdjustmentState({ lotId: "lot-1", grams: "75" });
    savePendingAdjustment(sDef, st, storage);

    expect(loadPendingAdjustment(sNonPkt, undefined, storage).idempotencyKey).not.toBe(st.idempotencyKey);
    expect(loadPendingAdjustment(sRestored, undefined, storage).idempotencyKey).not.toBe(st.idempotencyKey);
    expect(loadPendingAdjustment(sOtherActor, undefined, storage).idempotencyKey).not.toBe(st.idempotencyKey);
    expect(loadPendingAdjustment(sDef, undefined, storage).idempotencyKey).toBe(st.idempotencyKey);
  });

  it("STORAGE-02 & STORAGE-03: fails closed with PendingIdentityStorageError when storage is unavailable or write throws", () => {
    const scope = { bankId: "bank-1", workspaceEpoch: "ep-1", role: "administrator", demoProfile: "default" };
    const st = createFreshAdjustmentState({ lotId: "lot-1", grams: "50" });

    expect(() => savePendingAdjustment(scope, st, null)).toThrow(PendingIdentityStorageError);
    expect(() => loadPendingAdjustment(scope, undefined, null)).toThrow(PendingIdentityStorageError);

    const throwingWrite: StorageLike = {
      getItem: () => null,
      setItem: () => {
        throw new Error("QuotaExceededError");
      },
      removeItem: () => {},
      key: () => null,
      length: 0,
    };
    expect(() => savePendingAdjustment(scope, st, throwingWrite)).toThrow(PendingIdentityStorageError);
  });

  it("STORAGE-04: rejects silent write drop / stale non-null read-back mismatch and preserves prior identity", () => {
    const storage = createMemoryStorage();
    const scope = { bankId: "bank-1", workspaceEpoch: "ep-1", role: "administrator", demoProfile: "default" };
    const oldState = createFreshAdjustmentState({ lotId: "lot-1", grams: "50" });
    savePendingAdjustment(scope, oldState, storage);

    const staleStore: StorageLike = {
      ...storage,
      setItem: () => {
        // Silent no-op write leaving stale non-null prior entry
      },
    };
    const newerState = createFreshAdjustmentState({ lotId: "lot-1", grams: "60" });
    expect(() => savePendingAdjustment(scope, newerState, staleStore)).toThrow(PendingIdentityStorageError);
    expect(loadPendingAdjustment(scope, undefined, storage).idempotencyKey).toBe(oldState.idempotencyKey);
  });

  it("STORAGE-05 & STORAGE-06: rejects storage read errors and corrupted JSON instead of fabricating a new idle key", () => {
    const storage = createMemoryStorage();
    const scope = { bankId: "bank-1", workspaceEpoch: "ep-1", role: "administrator", demoProfile: "default" };

    const failingRead: StorageLike = {
      ...storage,
      getItem: () => {
        throw new Error("Synthetic read error");
      },
    };
    expect(() => loadPendingAdjustment(scope, undefined, failingRead)).toThrow(PendingIdentityStorageError);

    storage.setItem(makeAdjustmentStorageKey(scope), "invalid JSON");
    expect(() => loadPendingAdjustment(scope, undefined, storage)).toThrow(PendingIdentityStorageError);

    storage.setItem(makeAdjustmentStorageKey(scope), JSON.stringify({ idempotencyKey: "", payload: null }));
    expect(() => loadPendingAdjustment(scope, undefined, storage)).toThrow(PendingIdentityStorageError);
  });
});
