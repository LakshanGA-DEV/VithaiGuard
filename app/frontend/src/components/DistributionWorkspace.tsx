import React, { useState } from "react";
import { vithaiApi } from "../api/client";
import { ShareSheet } from "./ShareSheet";
import { computeOutstandingLoanGrams, computeRemainingRequestGrams, currentSeasonId } from "./DashboardWorkspace";
import type { OperationalSnapshot, UserRole } from "../types/api";
import { Field, ResultCard, TechnicalDetails, asList, asNumber, asRecord, codeLabel, grams, lotCode, reasonText, varietyName, type Translate, errorText } from "./ui";

interface Props {
  snapshot: OperationalSnapshot | null;
  role: UserRole;
  csrfToken: string;
  t: Translate;
  onRefresh: () => Promise<void>;
  onNotify: (msg: string, isError?: boolean) => void;
}

interface AskedRow {
  group: string;
  asked: number;
}

export const DistributionWorkspace: React.FC<Props> = ({ snapshot, role, csrfToken, t, onRefresh, onNotify }) => {
  const [anonymousGroupCode, setAnonymousGroupCode] = useState("FARMER-SYN-10");
  const [reqGrams, setReqGrams] = useState("1000");
  const [chosenVarietyId, setChosenVarietyId] = useState("");
  const [draftId, setDraftId] = useState<string | null>(null);
  const [draftSummary, setDraftSummary] = useState<Record<string, unknown> | null>(null);
  const [asked, setAsked] = useState<Record<string, AskedRow>>({});
  const [expectedRevision, setExpectedRevision] = useState<string>("1");
  const [approveIdemKey, setApproveIdemKey] = useState<string>("");
  const [approvalRes, setApprovalRes] = useState<Record<string, unknown> | null>(null);
  const [busyRequestId, setBusyRequestId] = useState<string | null>(null);

  const canWrite = role === "coordinator" || role === "administrator";
  const varieties = snapshot?.varieties ?? [];
  const lots = snapshot?.lots ?? [];
  const requests = snapshot?.requests ?? [];
  const activeSeasonId = (snapshot ? currentSeasonId(snapshot) : null) ?? "sea-1";
  const activeVarietyId =
    varieties.find((v) => v.variety_id === chosenVarietyId)?.variety_id ??
    varieties.find((v) => v.variety_id === "var-1")?.variety_id ??
    varieties[0]?.variety_id ??
    "var-1";

  async function handleNewRequest(e: React.FormEvent) {
    e.preventDefault();
    try {
      await vithaiApi.createRequest(
        csrfToken,
        {
          seasonId: activeSeasonId,
          varietyId: activeVarietyId,
          anonymousGroupCode: anonymousGroupCode.trim(),
          requestedGrams: Number(reqGrams),
          approvedMinGrams: 0,
          requestDateLocal: snapshot?.asOfDateLocal ?? "2026-12-03",
        },
        `ui-req-${Date.now()}`
      );
      await onRefresh();
      onNotify(t("distribution.request_registered", "Request saved."));
    } catch (err) {
      onNotify(errorText(t, err, t("distribution.request_failed", "Request could not be saved")), true);
    }
  }

  function chooseVariety(id: string) {
    // A suggestion belongs to one variety, so it is cleared when another one is chosen.
    setChosenVarietyId(id);
    setDraftId(null);
    setDraftSummary(null);
    setApprovalRes(null);
  }

  async function changeRequestStatus(requestId: string, status: string) {
    setBusyRequestId(requestId);
    try {
      await vithaiApi.updateRequestStatus(csrfToken, requestId, status);
      await onRefresh();
      onNotify(t("request.updated", "Request updated."));
    } catch (err) {
      onNotify(errorText(t, err, t("request.update_failed", "Request could not be changed")), true);
    } finally {
      setBusyRequestId(null);
    }
  }

  async function handleDraftM2() {
    try {
      const res = await vithaiApi.draftAllocation(csrfToken, { varietyId: activeVarietyId });
      setAsked(
        Object.fromEntries(
          requests.map((r) => [r.request_id, { group: r.anonymous_group_code, asked: computeRemainingRequestGrams(r) }])
        )
      );
      setDraftId(res.proposalId);
      setDraftSummary(res.summary ?? res);
      // The version the suggestion was really made from, even if another record was saved since the page loaded.
      const drafted = asRecord(asRecord(res).result).snapshotRevision;
      setExpectedRevision(String(typeof drafted === "number" ? drafted : snapshot?.bank.global_revision ?? 1));
      setApproveIdemKey(`ui-ap-${res.proposalId}`);
      setApprovalRes(null);
      onNotify(t("distribution.draft_created", "Suggestion ready. Check it, then approve."));
    } catch (err) {
      onNotify(errorText(t, err, t("distribution.draft_failed", "Could not make a suggestion")), true);
    }
  }

  async function handleApproveM2() {
    if (!draftId) return;
    try {
      const res = await vithaiApi.approveAllocation(
        csrfToken,
        draftId,
        Number(expectedRevision),
        approveIdemKey.trim() || `ui-ap-${draftId}`
      );
      setApprovalRes(res as Record<string, unknown>);
      await onRefresh();
      onNotify(t("distribution.approved", "Approved. Stock and loans are updated."));
    } catch (err) {
      const msg = errorText(t, err, t("distribution.approve_failed", "Approval failed"));
      setApprovalRes({ error: msg });
      onNotify(msg, true);
    }
  }

  const result = asRecord(asRecord(draftSummary).result ?? draftSummary);
  const lines = asList(result.lines);
  const metrics = asRecord(result.metrics);
  const approved = !!approvalRes && !approvalRes.error;
  const lotsFor = (requestId: string) =>
    asList(result.lotAssignments)
      .filter((a) => a.requestId === requestId)
      .map((a) => `${lotCode(lots, String(a.lotId))} (${grams(a.assignedGrams)})`)
      .join(", ");
  const forVariety = requests.filter((r) => r.variety_id === activeVarietyId);
  const partlyFilled = forVariety.filter((r) => r.request_status === "FULFILLED_PARTIAL").length;
  const nobodyWaiting = !forVariety.some((r) => r.request_status === "OPEN" || r.request_status === "FULFILLED_PARTIAL");
  const groupOfRequest = (id: string) => requests.find((r) => r.request_id === id)?.anonymous_group_code ?? id;

  return (
    <section id="tab-distribution" role="tabpanel" aria-label={t("nav.distribution", "Distribution & Loans")}>
      <div className="card">
        <h2>{t("distribution.register_request_title", "1. Note down a farmer's request")}</h2>
        <form id="form-request" onSubmit={handleNewRequest} className="form-grid">
          <Field label={t("col.group_code", "Farmer or group code")} hint={t("share.code_hint", "Use a code, not a personal name.")}>
            <input id="inp-req-group" value={anonymousGroupCode} onChange={(e) => setAnonymousGroupCode(e.target.value)} required />
          </Field>
          <Field label={t("forecast.variety", "Seed variety")}>
            <select value={activeVarietyId} onChange={(e) => chooseVariety(e.target.value)}>
              {varieties.map((v) => (
                <option key={v.variety_id} value={v.variety_id}>{varietyName(t, varieties, v.variety_id)}</option>
              ))}
            </select>
          </Field>
          <Field label={t("col.requested_g", "Seed asked for (g)")}>
            <input id="inp-req-grams" type="number" step="1" min="1" value={reqGrams} onChange={(e) => setReqGrams(e.target.value)} required />
          </Field>
          <button id="btn-register-request" className="btn" type="submit" disabled={!canWrite}>
            {t("action.register_request", "Save request")}
          </button>
        </form>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>{t("col.group_code", "Farmer or group code")}</th>
                <th>{t("col.variety", "Variety")}</th>
                <th>{t("col.requested_g", "Asked (g)")}</th>
                <th>{t("col.fulfilled_g", "Given (g)")}</th>
                <th>{t("col.remaining_g", "Still waiting (g)")}</th>
                <th>{t("col.status", "Status")}</th>
                <th>{t("col.action", "Action")}</th>
              </tr>
            </thead>
            <tbody>
              {requests.map((rq) => (
                <tr key={rq.request_id}>
                  <td>{rq.anonymous_group_code}</td>
                  <td>{varietyName(t, varieties, rq.variety_id)}</td>
                  <td>{rq.requested_grams.toLocaleString("en-IN")}</td>
                  <td>{(rq.fulfilled_grams ?? 0).toLocaleString("en-IN")}</td>
                  <td>{computeRemainingRequestGrams(rq).toLocaleString("en-IN")}</td>
                  <td><span className="badge">{codeLabel(t, rq.request_status)}</span></td>
                  <td>
                    {["OPEN", "FULFILLED_PARTIAL", "CANCELLED"].includes(rq.request_status) && (
                      <button
                        type="button"
                        className="btn btn-secondary btn-small"
                        disabled={!canWrite || busyRequestId !== null}
                        onClick={() =>
                          changeRequestStatus(
                            rq.request_id,
                            rq.request_status !== "CANCELLED" ? "CANCELLED" : (rq.fulfilled_grams ?? 0) > 0 ? "FULFILLED_PARTIAL" : "OPEN"
                          )
                        }
                      >
                        {rq.request_status === "CANCELLED" ? t("request.reopen", "Reopen") : rq.request_status === "OPEN" ? t("request.cancel", "Cancel") : t("request.close", "Close")}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card">
        <h2>{t("distribution.m2_title", "2. Share the seed fairly")}</h2>
        <p>{t("share.help", "The app suggests a split that protects the reserve and gives everyone as equal a share as possible. Nothing changes until you approve.")}</p>
        <p><strong>{t("forecast.variety", "Seed variety")}:</strong> {varietyName(t, varieties, activeVarietyId)}</p>
        {partlyFilled > 0 && (
          <div className="alert alert-info">{t("share.close_partly", "{count} request(s) for this variety got only part of the seed. Press Close beside them in the list above to share this variety again.", { count: partlyFilled })}</div>
        )}
        {nobodyWaiting && <p className="field-hint">{t("share.nobody", "Nobody is waiting for this variety. Save a request first, or choose another variety above.")}</p>}
        <div className="toolbar">
          <button id="btn-draft-m2" className="btn" type="button" onClick={handleDraftM2} disabled={!canWrite || nobodyWaiting}>
            {t("action.draft_allocation", "Suggest a fair share")}
          </button>
          <button id="btn-approve-m2" className="btn btn-secondary" type="button" onClick={handleApproveM2} disabled={!canWrite || !draftId || approved}>
            {draftId && lines.length > 0
              ? t("share.approve_total", "Approve and issue {grams}", { grams: grams(metrics.totalRecommendedGrams) })
              : t("action.approve_allocation", "Approve")}
          </button>
        </div>

        {draftSummary && (
          <>
            <ResultCard
              tone={asNumber(metrics.unmetGrams) > 0 ? "info" : "good"}
              title={t("share.summary", "Give out {issued} of {asked} asked for", {
                issued: grams(metrics.totalRecommendedGrams),
                asked: grams(metrics.totalRequestedGrams),
              })}
            >
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>{t("col.group_code", "Farmer or group code")}</th>
                      <th>{t("col.requested_g", "Asked (g)")}</th>
                      <th>{t("share.will_get", "Will get (g)")}</th>
                      <th>{t("share.met", "Share met")}</th>
                      <th>{t("share.from_lot", "From lot")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {lines.map((line) => {
                      const id = String(line.requestId);
                      return (
                        <tr key={id}>
                          <td>{asked[id]?.group ?? id}</td>
                          <td>{asked[id]?.asked.toLocaleString("en-IN") ?? "—"}</td>
                          <td><strong>{asNumber(line.recommendedGrams).toLocaleString("en-IN")}</strong></td>
                          <td>{Math.round(asNumber(line.fulfillmentRatio) * 100)}%</td>
                          <td>{lotsFor(id) || "—"}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              <ul>
                {asList(result.explanationFactors).map((f, i) => {
                  const params = asRecord(f.params);
                  return (
                    <li key={i}>
                      {reasonText(t, f.code, params.lotId ? { ...params, lotId: lotCode(lots, String(params.lotId)) } : params)}
                    </li>
                  );
                })}
              </ul>
            </ResultCard>
            {lines.length > 0 && (
              <ShareSheet
                t={t}
                approved={approved}
                date={snapshot?.asOfDateLocal ?? ""}
                varietyEn={varieties.find((v) => v.variety_id === activeVarietyId)?.name_en ?? ""}
                varietyTa={varieties.find((v) => v.variety_id === activeVarietyId)?.name_ta ?? ""}
                rows={lines.map((line) => {
                  const id = String(line.requestId);
                  return {
                    id,
                    group: asked[id]?.group ?? id,
                    asked: asked[id]?.asked ?? null,
                    given: asNumber(line.recommendedGrams),
                    percent: Math.round(asNumber(line.fulfillmentRatio) * 100),
                  };
                })}
              />
            )}
            <TechnicalDetails t={t} id="m2-draft-result" data={draftSummary} />
          </>
        )}
        <details className="tech">
          <summary>{t("share.safety", "Approval safety check")}</summary>
          <div className="form-grid">
            <Field label={t("distribution.expected_rev_aria", "Record version this suggestion was made from")}>
              <input id="inp-m2-expected-rev" type="number" step="1" min="0" value={expectedRevision} onChange={(e) => setExpectedRevision(e.target.value)} />
            </Field>
            <Field label={t("distribution.idem_key_aria", "Approval key (stops double issue)")}>
              <input id="inp-m2-idem-key" value={approveIdemKey} onChange={(e) => setApproveIdemKey(e.target.value)} />
            </Field>
          </div>
        </details>

        {approvalRes && (
          <>
            {approvalRes.error ? (
              <ResultCard tone="bad" title={t("distribution.approve_failed", "Approval failed")}>
                <p>{String(approvalRes.error)}</p>
              </ResultCard>
            ) : (
              <ResultCard tone="good" title={t("share.issued", "{grams} issued as {count} loan(s)", {
                grams: grams(approvalRes.issuedGrams),
                count: Array.isArray(approvalRes.loanIds) ? approvalRes.loanIds.length : 0,
              })}>
                <p>{t("share.see_loans", "The loans and return dates are listed below.")}</p>
              </ResultCard>
            )}
            <TechnicalDetails t={t} id="m2-approval-result" data={approvalRes} />
          </>
        )}
      </div>

      <div className="card">
        <h2>{t("distribution.loans_title", "Seed loans")}</h2>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>{t("col.group_code", "Farmer or group code")}</th>
                <th>{t("col.lot_code", "Lot")}</th>
                <th>{t("col.issued_g", "Issued (g)")}</th>
                <th>{t("col.contractual_due_g", "To return (g)")}</th>
                <th>{t("col.credited_g", "Returned (g)")}</th>
                <th>{t("col.waived_g", "Waived (g)")}</th>
                <th>{t("col.outstanding_g", "Still due (g)")}</th>
                <th>{t("col.due_date", "Due date")}</th>
                <th>{t("col.status", "Status")}</th>
              </tr>
            </thead>
            <tbody>
              {(snapshot?.loans ?? []).map((ln) => (
                <tr key={ln.loan_id} title={ln.loan_id}>
                  <td>{groupOfRequest(ln.request_id)}</td>
                  <td>{lotCode(lots, ln.lot_id)}</td>
                  <td>{ln.issued_grams.toLocaleString("en-IN")}</td>
                  <td>{ln.contractual_due_grams.toLocaleString("en-IN")}</td>
                  <td>{(ln.credited_grams ?? 0).toLocaleString("en-IN")}</td>
                  <td>{ln.waived_grams.toLocaleString("en-IN")}</td>
                  <td>{computeOutstandingLoanGrams(ln).toLocaleString("en-IN")}</td>
                  <td>{ln.due_date_local}</td>
                  <td><span className="badge">{codeLabel(t, ln.loan_status)}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card" id="v08-policy-gate-card">
        <h3>{t("policy.gated_title", "Not available yet")}</h3>
        <p>{t("policy.gated_desc", "Recording seed returns and topping up partly filled requests are locked until the rules are approved.")}</p>
        <div className="toolbar">
          <button className="btn btn-secondary" type="button" disabled aria-disabled="true" title={t("policy.c05_locked_title", "Waiting for approval of rule C05")}>
            {t("policy.c05_locked", "Record a seed return (locked)")}
          </button>
          <button className="btn btn-secondary" type="button" disabled aria-disabled="true" title={t("policy.bpart_locked_title", "Waiting for approval of rule B-PART")}>
            {t("policy.bpart_locked", "Top up a partly filled request (locked)")}
          </button>
        </div>
      </div>
    </section>
  );
};
