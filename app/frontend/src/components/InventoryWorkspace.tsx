import React, { useEffect, useMemo, useState } from "react";
import { ApiError, vithaiApi } from "../api/client";
import type { OperationalSnapshot, UserRole } from "../types/api";
import {
  PendingIdentityStorageError,
  isUnresolvedAdjustment,
  recordDefinitiveInitialRejection,
  createFreshAdjustmentState,
  loadPendingAdjustment,
  makeAdjustmentStorageKey,
  savePendingAdjustment,
  type AdjustmentDraftPayload,
  type AdjustmentScope,
  type PersistedAdjustmentState,
} from "../utils/adjustmentPersistence";

interface Props {
  scopeReady: boolean;
  snapshot: OperationalSnapshot | null;
  role: UserRole;
  actorId?: string;
  csrfToken: string;
  demoProfile: string;
  workspaceEpoch: string;
  t: (k: string, fb?: string) => string;
  onRefresh: () => Promise<void>;
  onNotify: (msg: string, isError?: boolean) => void;
}

interface ScopedAdjustmentState {
  scopeKey: string;
  hydrated: boolean;
  corruptBlocked: boolean;
  storageError: string | null;
  data: PersistedAdjustmentState;
}

function hydrateScope(scope: AdjustmentScope, scopeKey: string): ScopedAdjustmentState {
  try {
    const loaded = loadPendingAdjustment(scope);
    return {
      scopeKey,
      hydrated: true,
      corruptBlocked: false,
      storageError: null,
      data: loaded,
    };
  } catch (err) {
    const msg =
      err instanceof Error
        ? err.message
        : "Unable to read pending adjustment identity from storage; explicit operator reconciliation required.";
    return {
      scopeKey,
      hydrated: true,
      corruptBlocked: true,
      storageError: msg,
      data: createFreshAdjustmentState(),
    };
  }
}

export const InventoryWorkspace: React.FC<Props> = ({
  scopeReady,
  snapshot,
  role,
  actorId,
  csrfToken,
  demoProfile,
  workspaceEpoch,
  t,
  onRefresh,
  onNotify,
}) => {
  const [search, setSearch] = useState("");
  const [eligFilter, setEligFilter] = useState("ALL");

  // Create Variety state
  const [newVarId, setNewVarId] = useState("");
  const [newVarCode, setNewVarCode] = useState("");
  const [newVarNameEn, setNewVarNameEn] = useState("");
  const [newVarNameTa, setNewVarNameTa] = useState("");
  const [newVarPacket, setNewVarPacket] = useState(false);
  const [varietyRes, setVarietyRes] = useState<Record<string, unknown> | null>(null);

  // Receipt state
  const [lotCode, setLotCode] = useState("");
  const [grams, setGrams] = useState("1000");
  const [varietyId, setVarietyId] = useState("var-1");
  const [receiptRes, setReceiptRes] = useState<Record<string, unknown> | null>(null);

  // Quality Test state
  const [testLotId, setTestLotId] = useState("");
  const [testedCount, setTestedCount] = useState("100");
  const [germCount, setGermCount] = useState("88");
  const [sampleGrams, setSampleGrams] = useState("25");
  const [qualityRes, setQualityRes] = useState<Record<string, unknown> | null>(null);

  // Persistent Logical Adjustment Identity bound to actual (bankId, workspaceEpoch, role, actorId, demoProfile)
  const adjScope: AdjustmentScope = useMemo(
    () => ({
      bankId: snapshot?.bank?.seed_bank_id ?? "bank-1",
      workspaceEpoch: workspaceEpoch || "ep0",
      role,
      actorId: actorId || role,
      demoProfile: demoProfile || "default",
    }),
    [snapshot?.bank?.seed_bank_id, workspaceEpoch, role, actorId, demoProfile]
  );
  const scopeKey = makeAdjustmentStorageKey(adjScope);

  // Single atomic scoped state object with explicit hydration gate — prevents any cross-scope
  // write of prior-render state before React hydrates the new scope.
  const [scopedAdj, setScopedAdj] = useState<ScopedAdjustmentState>(() => scopeReady ? hydrateScope(adjScope, scopeKey) : ({
    scopeKey, hydrated: false, corruptBlocked: false, storageError: null, data: createFreshAdjustmentState(),
  }));
  const [isSubmittingAdj, setIsSubmittingAdj] = useState(false);

  // Re-hydrate atomically whenever scopeKey changes
  useEffect(() => {
    if (!scopeReady || (scopedAdj.scopeKey === scopeKey && scopedAdj.hydrated)) return;
    setScopedAdj(hydrateScope(adjScope, scopeKey));
  }, [scopeReady, scopeKey, adjScope, scopedAdj.scopeKey, scopedAdj.hydrated]);

  // Persist ONLY when hydrated AND scopedAdj.scopeKey === current scopeKey AND not blocked on corrupt/unreadable storage
  useEffect(() => {
    if (!scopeReady || !scopedAdj.hydrated || scopedAdj.scopeKey !== scopeKey || scopedAdj.corruptBlocked) {
      return;
    }
    try {
      savePendingAdjustment(adjScope, scopedAdj.data);
      if (scopedAdj.storageError !== null) {
        setScopedAdj((prev) => (prev.scopeKey === scopeKey ? { ...prev, storageError: null } : prev));
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : String(err);
      setScopedAdj((prev) => (prev.scopeKey === scopeKey ? { ...prev, storageError: msg } : prev));
    }
  }, [scopeReady, scopeKey, adjScope, scopedAdj.hydrated, scopedAdj.scopeKey, scopedAdj.corruptBlocked, scopedAdj.data]);

  const adjData = scopedAdj.data;
  const adjSeasonId = adjData.payload.seasonId;
  const adjLotId = adjData.payload.lotId;
  const adjKind = adjData.payload.eventKind;
  const adjGrams = adjData.payload.grams;
  const adjReasonText = adjData.payload.reasonText;
  const adjCounterMovementId = adjData.payload.counterEntryMovementId;
  const adjIdemKey = adjData.idempotencyKey;
  const adjDispatchedPayload = adjData.dispatchedPayload;
  const adjStatus = adjData.status;
  const adjustmentRes = adjData.lastReceipt;
  const adjStorageError = scopedAdj.storageError;
  const isCorruptBlocked = scopedAdj.corruptBlocked;

  function patchAdjData(updater: (prev: PersistedAdjustmentState) => PersistedAdjustmentState) {
    setScopedAdj((prev) => {
      if (prev.scopeKey !== scopeKey) return prev;
      return { ...prev, data: updater(prev.data) };
    });
  }

  function patchAdjPayload(patch: Partial<AdjustmentDraftPayload>) {
    patchAdjData((prev) => isUnresolvedAdjustment(prev.status) || prev.status === "committed" ? prev : ({
      ...prev,
      payload: { ...prev.payload, ...patch },
      updatedAtIso: new Date().toISOString(),
    }));
  }

  const canWrite = role === "coordinator" || role === "administrator";
  const isAdmin = role === "administrator";
  const seasons = snapshot?.seasons ?? [];
  const varieties = snapshot?.varieties ?? [];
  const lots = (snapshot?.lots ?? []).filter((l) => {
    const mSearch =
      !search ||
      l.lot_code.toLowerCase().includes(search.toLowerCase()) ||
      l.variety_id.toLowerCase().includes(search.toLowerCase());
    const mElig = eligFilter === "ALL" || l.distribution_eligibility === eligFilter;
    return mSearch && mElig;
  });

  const hasUnresolvedPending = isUnresolvedAdjustment(adjStatus);
  const adjFieldsLocked = !scopeReady || hasUnresolvedPending || adjStatus === "committed" || isSubmittingAdj || isCorruptBlocked || !scopedAdj.hydrated || scopedAdj.scopeKey !== scopeKey;

  function handleStartNewLogicalAdjustment() {
    if (!scopeReady || !canWrite || isCorruptBlocked || hasUnresolvedPending || isSubmittingAdj || !scopedAdj.hydrated || scopedAdj.scopeKey !== scopeKey) return;
    const fresh = createFreshAdjustmentState({
      seasonId: adjSeasonId || seasons[0]?.season_id || "sea-1",
      lotId: adjLotId || lots[0]?.lot_id || "",
      eventKind: adjKind,
      grams: adjGrams,
      reasonText: adjReasonText,
      counterEntryMovementId: adjCounterMovementId,
    });
    try {
      savePendingAdjustment(adjScope, fresh);
      setScopedAdj({
        scopeKey,
        hydrated: true,
        corruptBlocked: false,
        storageError: null,
        data: fresh,
      });
      onNotify(t("inventory.adj_new_key_ready", "Generated new logical adjustment key for a distinct operation."));
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to persist new logical adjustment key.";
      setScopedAdj((prev) => ({ ...prev, storageError: msg }));
      onNotify(msg, true);
    }
  }

  async function handleCreateVariety(e: React.FormEvent) {
    e.preventDefault();
    try {
      const res = await vithaiApi.createVariety(
        csrfToken,
        {
          varietyId: newVarId.trim(),
          varietyCode: newVarCode.trim(),
          cropType: "PADDY",
          nameEn: newVarNameEn.trim(),
          nameTa: newVarNameTa.trim() || newVarNameEn.trim(),
          enforceWholePackets: newVarPacket,
          packetGramsNum: newVarPacket ? 500 : null,
          packetGramsDen: newVarPacket ? 1 : null,
        },
        `ui-var-${Date.now()}`
      );
      setVarietyRes(res);
      setVarietyId(newVarId.trim());
      setNewVarId("");
      setNewVarCode("");
      setNewVarNameEn("");
      setNewVarNameTa("");
      await onRefresh();
      onNotify(t("inventory.variety_created", "Seed variety registered."));
    } catch (err) {
      const msg = err instanceof Error ? err.message : t("inventory.variety_failed", "Variety creation failed");
      setVarietyRes({ error: msg, status: err instanceof ApiError ? err.status : undefined });
      onNotify(msg, true);
    }
  }

  async function handleReceipt(e: React.FormEvent) {
    e.preventDefault();
    try {
      const res = await vithaiApi.createReceipt(
        csrfToken,
        {
          varietyId: varietyId || varieties[0]?.variety_id || "var-1",
          lotCode: lotCode.trim(),
          grams: Number(grams),
          intakeDateLocal: snapshot?.asOfDateLocal ?? "2026-12-03",
        },
        `ui-rcpt-${Date.now()}`
      );
      setReceiptRes(res);
      setLotCode("");
      await onRefresh();
      onNotify(t("inventory.receipt_recorded", "Physical seed receipt recorded."));
    } catch (err) {
      const msg = err instanceof Error ? err.message : t("inventory.receipt_failed", "Receipt failed");
      setReceiptRes({ error: msg, status: err instanceof ApiError ? err.status : undefined });
      onNotify(msg, true);
    }
  }

  async function handleQualityTest(e: React.FormEvent) {
    e.preventDefault();
    try {
      const res = await vithaiApi.createQualityTest(
        csrfToken,
        {
          lotId: testLotId || lots[0]?.lot_id,
          testDateLocal: snapshot?.asOfDateLocal ?? "2026-12-03",
          testMethod: "RAG_DOLL_CLOTH",
          testedSeedCount: Number(testedCount),
          germinatedSeedCount: Number(germCount),
          destructiveSampleGrams: Number(sampleGrams),
          notes: "Coordinator germination test",
        },
        `ui-qt-${Date.now()}`
      );
      setQualityRes(res);
      await onRefresh();
      onNotify(t("inventory.test_recorded", "Quality assessment recorded with atomic destructive sample deduction."));
    } catch (err) {
      const msg = err instanceof Error ? err.message : t("inventory.test_failed", "Quality test failed");
      setQualityRes({ error: msg, status: err instanceof ApiError ? err.status : undefined });
      onNotify(msg, true);
    }
  }

  async function dispatchAdjustment(useImmutableDispatched: boolean) {
    if (!scopeReady || !canWrite || isSubmittingAdj || isCorruptBlocked || !scopedAdj.hydrated || scopedAdj.scopeKey !== scopeKey) return;
    if (hasUnresolvedPending && !useImmutableDispatched) return;
    if ((hasUnresolvedPending || adjStatus === "committed") && !adjDispatchedPayload) return;

    const firstDispatch = !adjDispatchedPayload && (adjStatus === "idle" || adjStatus === "rejected");
    const effectivePayload: AdjustmentDraftPayload =
      (useImmutableDispatched || adjStatus === "committed") && adjDispatchedPayload
        ? adjDispatchedPayload
        : {
            seasonId: adjSeasonId || seasons[0]?.season_id || "sea-1",
            lotId: adjLotId || lots[0]?.lot_id || "",
            eventKind: adjKind,
            grams: adjGrams,
            reasonText: adjReasonText.trim(),
            counterEntryMovementId: adjCounterMovementId.trim(),
          };

    const trimmedKey = adjIdemKey.trim();
    const parsedInt = Number(effectivePayload.grams);

    if (!effectivePayload.reasonText) {
      const msg = t("inventory.adj_reason_required", "Adjustment reason text is required.");
      patchAdjData((p) => isUnresolvedAdjustment(p.status) ? p : ({ ...p, status: "rejected", lastError: msg, lastReceipt: { error: msg } }));
      onNotify(msg, true);
      return;
    }
    if (!Number.isInteger(parsedInt) || parsedInt <= 0) {
      const msg = t("inventory.adj_grams_positive_int", "Adjustment quantity must be a positive integer in grams.");
      patchAdjData((p) => isUnresolvedAdjustment(p.status) ? p : ({ ...p, status: "rejected", lastError: msg, lastReceipt: { error: msg } }));
      onNotify(msg, true);
      return;
    }
    if (effectivePayload.eventKind === "REVERSAL_CORRECTION" && !isAdmin) {
      const msg = t("inventory.adj_reversal_admin_only", "Administrator role is required for REVERSAL_CORRECTION.");
      patchAdjData((p) => isUnresolvedAdjustment(p.status) ? p : ({ ...p, status: "rejected", lastError: msg, lastReceipt: { error: msg } }));
      onNotify(msg, true);
      return;
    }
    if (effectivePayload.eventKind === "REVERSAL_CORRECTION" && !effectivePayload.counterEntryMovementId) {
      const msg = t("inventory.adj_target_required", "Counter-entry movement ID is required for REVERSAL_CORRECTION.");
      patchAdjData((p) => isUnresolvedAdjustment(p.status) ? p : ({ ...p, status: "rejected", lastError: msg, lastReceipt: { error: msg } }));
      onNotify(msg, true);
      return;
    }

    const inFlightState: PersistedAdjustmentState = {
      idempotencyKey: trimmedKey,
      payload: effectivePayload,
      dispatchedPayload: effectivePayload,
      status: "in_flight",
      lastReceipt: adjustmentRes,
      lastError: null,
      updatedAtIso: new Date().toISOString(),
    };

    // FAIL CLOSED: durably persist logical key + immutable canonical payload BEFORE any network write!
    try {
      savePendingAdjustment(adjScope, inFlightState);
    } catch (err) {
      const msg =
        err instanceof PendingIdentityStorageError
          ? err.message
          : t("inventory.adj_storage_fail_closed", "Unable to persist pending transaction identity; dispatch blocked fail-closed.");
      setScopedAdj((prev) => ({
        ...prev,
        storageError: msg,
        data: { ...prev.data, lastReceipt: { error: msg, failClosed: true } },
      }));
      onNotify(msg, true);
      return;
    }

    setIsSubmittingAdj(true);
    setScopedAdj((prev) => ({
      ...prev,
      storageError: null,
      data: inFlightState,
    }));

    const deltaGrams = effectivePayload.eventKind === "PHYSICAL_LOSS" ? -parsedInt : parsedInt;

    try {
      const res = await vithaiApi.createAdjustment(
        csrfToken,
        {
          seasonId: effectivePayload.seasonId,
          lotId: effectivePayload.lotId,
          eventKind: effectivePayload.eventKind,
          deltaGrams,
          reasonText: effectivePayload.reasonText,
          ...(effectivePayload.eventKind === "REVERSAL_CORRECTION"
            ? { counterEntryMovementId: effectivePayload.counterEntryMovementId }
            : {}),
        },
        trimmedKey
      );
      if (typeof res.movementId !== "string" || res.eventKind !== effectivePayload.eventKind || res.deltaGrams !== deltaGrams) {
        throw new Error("Adjustment receipt is missing or inconsistent; reconciliation required.");
      }
      const committed: PersistedAdjustmentState = {
        ...inFlightState, status: "committed", lastReceipt: res as Record<string, unknown>,
        lastError: null, updatedAtIso: new Date().toISOString(),
      };
      savePendingAdjustment(adjScope, committed);
      patchAdjData(() => committed);
      onNotify(t("inventory.adjustment_recorded", "Stock adjustment recorded atomically with persistent idempotency."));
      try { await onRefresh(); } catch { onNotify("Adjustment receipt preserved; refresh the workspace before further operations.", true); }
    } catch (err) {
      // A rejection on a retry (including 401, 403 or 409) does not prove the earlier
      // attempt did not commit. Conservatively retain the exact operation until reconciled.
      const msg = err instanceof Error ? err.message : t("inventory.adjustment_failed", "Stock adjustment failed");
      if (firstDispatch && err instanceof ApiError) {
        try {
          const rejected = recordDefinitiveInitialRejection(adjScope, inFlightState, err.status, err.code, msg);
          patchAdjData(() => rejected);
          onNotify(msg, true);
          return;
        } catch { /* Unrecognized response or storage failure: keep the original operation pending. */ }
      }
      const pending: PersistedAdjustmentState = {
        ...inFlightState, status: "ambiguous_pending_reconcile", lastError: msg,
        lastReceipt: null, updatedAtIso: new Date().toISOString(),
      };
      try { savePendingAdjustment(adjScope, pending); }
      catch (storageErr) {
        const detail = storageErr instanceof Error ? storageErr.message : String(storageErr);
        setScopedAdj((prev) => prev.scopeKey === scopeKey ? { ...prev, storageError: detail } : prev);
      }
      patchAdjData(() => pending);
      onNotify(msg + " — reconcile the original adjustment key before starting another operation.", true);
    } finally {
      setIsSubmittingAdj(false);
    }
  }

  async function handleAdjustment(e: React.FormEvent) {
    e.preventDefault();
    await dispatchAdjustment(adjStatus === "committed");
  }

  return (
    <section id="tab-inventory" role="tabpanel" aria-label={t("nav.inventory", "Inventory & Quality")}>
      <div className="card">
        <h2>{t("inventory.title", "Inventory Lots & Eligibility")}</h2>
        <div className="toolbar">
          <input
            id="lot-search"
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder={t("inventory.search_placeholder", "Search lot code or variety...")}
            aria-label={t("inventory.search_aria", "Search lots")}
            style={{ maxWidth: 260 }}
          />
          <select id="lot-filter" value={eligFilter} onChange={(e) => setEligFilter(e.target.value)} aria-label={t("inventory.filter_aria", "Filter eligibility")} style={{ maxWidth: 220 }}>
            <option value="ALL">{t("inventory.filter_all", "All Eligibility States")}</option>
            <option value="ELIGIBLE">ELIGIBLE</option>
            <option value="HOLD_UNTESTED">HOLD_UNTESTED</option>
            <option value="QUARANTINED">QUARANTINED</option>
            <option value="HOLD_FAILED_QUALITY">HOLD_FAILED_QUALITY</option>
          </select>
        </div>
        <table>
          <thead>
            <tr>
              <th>{t("col.lot_code", "Lot Code")}</th>
              <th>{t("col.variety", "Variety")}</th>
              <th>{t("col.physical_g", "Physical (g)")}</th>
              <th>{t("col.reserved_g", "Regen Reserved (g)")}</th>
              <th>{t("col.eligible_g", "Eligible (g)")}</th>
              <th>{t("col.quality", "Quality")}</th>
              <th>{t("col.eligibility", "Eligibility")}</th>
            </tr>
          </thead>
          <tbody>
            {lots.map((l) => (
              <tr key={l.lot_id} data-lot-id={l.lot_id}>
                <td>{l.lot_code}</td>
                <td>{l.variety_id}</td>
                <td>{l.physical_mass_grams.toLocaleString()}</td>
                <td>{(l.committed_regen_reserved_grams ?? 0).toLocaleString()}</td>
                <td>{l.eligible_unreserved_grams.toLocaleString()}</td>
                <td>{l.quality_test_status}</td>
                <td><span className="badge">{l.distribution_eligibility}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="card">
        <h3>{t("inventory.create_variety_title", "Register Seed Variety")}</h3>
        <form id="form-create-variety" onSubmit={handleCreateVariety} className="form-grid">
          <input id="inp-var-id" value={newVarId} onChange={(e) => setNewVarId(e.target.value)} placeholder={t("inventory.var_id_placeholder", "Variety ID (e.g. var-new-01)")} aria-label={t("col.variety", "Variety ID")} required />
          <input id="inp-var-code" value={newVarCode} onChange={(e) => setNewVarCode(e.target.value)} placeholder={t("inventory.var_code_placeholder", "Variety Code (e.g. V-NEW)")} aria-label={t("inventory.var_code_aria", "Variety Code")} required />
          <input id="inp-var-name-en" value={newVarNameEn} onChange={(e) => setNewVarNameEn(e.target.value)} placeholder={t("inventory.var_name_en_placeholder", "English Name")} aria-label={t("inventory.var_name_en_aria", "Variety English Name")} required />
          <input id="inp-var-name-ta" value={newVarNameTa} onChange={(e) => setNewVarNameTa(e.target.value)} placeholder={t("inventory.var_name_ta_placeholder", "Tamil Name")} aria-label={t("inventory.var_name_ta_aria", "Variety Tamil Name")} />
          <label style={{ display: "flex", alignItems: "center", gap: 6 }}>
            <input id="chk-var-packet" type="checkbox" checked={newVarPacket} onChange={(e) => setNewVarPacket(e.target.checked)} />
            {t("inventory.enforce_whole_packets", "Enforce Whole Packets (500 g)")}
          </label>
          <button id="btn-create-variety" className="btn" type="submit" disabled={!canWrite}>{t("action.create_variety", "Register Variety")}</button>
        </form>
        {varietyRes && <pre id="variety-result" style={{ overflowX: "auto", fontSize: "0.82rem" }}>{JSON.stringify(varietyRes, null, 2)}</pre>}
      </div>

      <div className="card">
        <h3>{t("inventory.record_receipt_title", "Record Physical Receipt")}</h3>
        <form id="form-receipt" onSubmit={handleReceipt} className="form-grid">
          <input id="inp-rcpt-variety" value={varietyId} onChange={(e) => setVarietyId(e.target.value)} placeholder={t("col.variety", "Variety ID")} aria-label={t("col.variety", "Variety ID")} />
          <input id="inp-rcpt-lot-code" value={lotCode} onChange={(e) => setLotCode(e.target.value)} placeholder={t("inventory.lot_code_placeholder", "Lot Code (e.g. LOT-2026-09)")} aria-label={t("col.lot_code", "Lot Code")} required />
          <input id="inp-rcpt-grams" type="number" step="1" min="1" value={grams} onChange={(e) => setGrams(e.target.value)} placeholder={t("col.physical_g", "Integer Grams")} aria-label={t("col.physical_g", "Receipt Grams")} required />
          <button id="btn-record-receipt" className="btn" type="submit" disabled={!canWrite}>{t("action.record_receipt", "Record Receipt")}</button>
        </form>
        {receiptRes && <pre id="receipt-result" style={{ overflowX: "auto", fontSize: "0.82rem" }}>{JSON.stringify(receiptRes, null, 2)}</pre>}
      </div>

      <div className="card">
        <h3>{t("inventory.record_test_title", "Record Germination & Quality Test")}</h3>
        <form id="form-quality-test" onSubmit={handleQualityTest} className="form-grid">
          <select id="sel-qt-lot" value={testLotId || lots[0]?.lot_id || ""} onChange={(e) => setTestLotId(e.target.value)} aria-label={t("inventory.test_lot_aria", "Lot for Quality Test")}>
            {lots.map((l) => <option key={l.lot_id} value={l.lot_id}>{l.lot_code} ({l.physical_mass_grams} g)</option>)}
          </select>
          <input id="inp-qt-tested" type="number" step="1" min="1" value={testedCount} onChange={(e) => setTestedCount(e.target.value)} aria-label={t("inventory.tested_count", "Tested Seed Count")} />
          <input id="inp-qt-germ" type="number" step="1" min="0" value={germCount} onChange={(e) => setGermCount(e.target.value)} aria-label={t("inventory.germ_count", "Germinated Seed Count")} />
          <input id="inp-qt-sample-grams" type="number" step="1" min="0" value={sampleGrams} onChange={(e) => setSampleGrams(e.target.value)} aria-label={t("inventory.sample_grams", "Destructive Sample Grams")} />
          <button id="btn-submit-test" className="btn" type="submit" disabled={!canWrite || lots.length === 0}>{t("action.submit_test", "Submit Quality Test")}</button>
        </form>
        {qualityRes && <pre id="quality-test-result" style={{ overflowX: "auto", fontSize: "0.82rem" }}>{JSON.stringify(qualityRes, null, 2)}</pre>}
      </div>

      <div className="card">
        <h3>{t("inventory.stock_adjustment_title", "Record Stock Adjustment (Physical Loss / Reversal)")}</h3>
        <div
          id="adj-op-status"
          data-adj-status={adjStatus}
          data-adj-scope={scopeKey}
          data-adj-hydrated={String(scopedAdj.hydrated && scopedAdj.scopeKey === scopeKey)}
          data-adj-corrupt-blocked={String(isCorruptBlocked)}
          style={{ fontSize: "0.82rem", marginBottom: 8 }}
        >
          <strong>{t("inventory.adj_status_label", "Operation Status")}:</strong> {isCorruptBlocked ? "corrupt_storage_blocked" : adjStatus}
        </div>
        {adjStorageError && (
          <div id="adj-storage-error" className="alert alert-error" role="alert" style={{ marginBottom: 12 }}>
            {adjStorageError}
          </div>
        )}
        {hasUnresolvedPending && !isCorruptBlocked && (
          <div id="adj-reconcile-banner" className="alert alert-error" role="alert" style={{ marginBottom: 12 }}>
            <div>
              {t(
                "inventory.adj_ambiguous_reconcile",
                "Transport outcome ambiguous — logical key preserved. Reconcile with the same key instead of creating a new key."
              )}{" "}
              (<code>{adjIdemKey}</code>)
            </div>
            <div className="toolbar" style={{ marginTop: 8 }}>
              <button
                id="btn-adj-reconcile"
                className="btn"
                type="button"
                onClick={() => dispatchAdjustment(true)}
                disabled={!scopeReady || !canWrite || isSubmittingAdj}
              >
                {t("action.reconcile_adjustment", "Reconcile Same Key")}
              </button>
            </div>
          </div>
        )}
        <form id="form-stock-adjustment" onSubmit={handleAdjustment} className="form-grid">
          <select id="sel-adj-season" disabled={adjFieldsLocked} value={adjSeasonId || seasons[0]?.season_id || ""} onChange={(e) => patchAdjPayload({ seasonId: e.target.value })} aria-label={t("inventory.adj_season_aria", "Season for Stock Adjustment")}>
            {seasons.map((s) => <option key={s.season_id} value={s.season_id}>{s.season_code} ({s.season_id})</option>)}
          </select>
          <select id="sel-adj-lot" disabled={adjFieldsLocked} value={adjLotId || lots[0]?.lot_id || ""} onChange={(e) => patchAdjPayload({ lotId: e.target.value })} aria-label={t("inventory.adj_lot_aria", "Lot for Stock Adjustment")}>
            {lots.map((l) => <option key={l.lot_id} value={l.lot_id}>{l.lot_code} ({l.physical_mass_grams} g)</option>)}
          </select>
          <select id="sel-adj-kind" disabled={adjFieldsLocked} value={adjKind} onChange={(e) => patchAdjPayload({ eventKind: e.target.value as "PHYSICAL_LOSS" | "REVERSAL_CORRECTION" })} aria-label={t("inventory.adj_kind_aria", "Adjustment Kind")}>
            <option value="PHYSICAL_LOSS">PHYSICAL_LOSS</option>
            <option value="REVERSAL_CORRECTION" disabled={!isAdmin}>REVERSAL_CORRECTION (Admin)</option>
          </select>
          <input id="inp-adj-grams" disabled={adjFieldsLocked} type="number" step="1" min="1" value={adjGrams} onChange={(e) => patchAdjPayload({ grams: e.target.value })} aria-label={t("inventory.adj_grams_aria", "Adjustment Grams")} required />
          <input id="inp-adj-reason" disabled={adjFieldsLocked} value={adjReasonText} onChange={(e) => patchAdjPayload({ reasonText: e.target.value })} placeholder={t("inventory.adj_reason_placeholder", "Adjustment Reason")} aria-label={t("inventory.adj_reason_aria", "Adjustment Reason")} required />
          {adjKind === "REVERSAL_CORRECTION" && (
            <input id="inp-adj-target-movement" disabled={adjFieldsLocked} value={adjCounterMovementId} onChange={(e) => patchAdjPayload({ counterEntryMovementId: e.target.value })} placeholder={t("inventory.adj_target_movement_placeholder", "Target Movement ID to Reverse")} aria-label={t("inventory.adj_target_movement_aria", "Target Movement ID")} required />
          )}
          <input
            id="inp-adj-idem-key"
            value={adjIdemKey}
            readOnly
            aria-readonly="true"
            placeholder={t("inventory.adj_idem_placeholder", "Idempotency-Key")}
            aria-label={t("inventory.adj_idem_aria", "Adjustment Idempotency Key")}
            required
          />
          <button id="btn-adj-new-key" className="btn btn-secondary" type="button" onClick={handleStartNewLogicalAdjustment} disabled={!scopeReady || !canWrite || isSubmittingAdj || hasUnresolvedPending || isCorruptBlocked || !scopedAdj.hydrated || scopedAdj.scopeKey !== scopeKey}>
            {t("action.new_idempotency_key", "New Logical Key")}
          </button>
          <button
            id="btn-submit-adjustment"
            className="btn"
            type="submit"
            disabled={!scopeReady || !canWrite || isSubmittingAdj || isCorruptBlocked || hasUnresolvedPending || !scopedAdj.hydrated || scopedAdj.scopeKey !== scopeKey || lots.length === 0 || (adjKind === "REVERSAL_CORRECTION" && !isAdmin)}
          >
            {t("action.submit_adjustment", "Submit Stock Adjustment")}
          </button>
        </form>
        {adjustmentRes && <pre id="adjustment-result" style={{ overflowX: "auto", fontSize: "0.82rem" }}>{JSON.stringify(adjustmentRes, null, 2)}</pre>}
      </div>
    </section>
  );
};
