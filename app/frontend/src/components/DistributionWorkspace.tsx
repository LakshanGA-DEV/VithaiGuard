import React, { useState } from "react";
import { vithaiApi } from "../api/client";
import { computeOutstandingLoanGrams, computeRemainingRequestGrams } from "./DashboardWorkspace";
import type { OperationalSnapshot, UserRole } from "../types/api";

interface Props {
  snapshot: OperationalSnapshot | null;
  role: UserRole;
  csrfToken: string;
  t: (k: string, fb?: string) => string;
  onRefresh: () => Promise<void>;
  onNotify: (msg: string, isError?: boolean) => void;
}

export const DistributionWorkspace: React.FC<Props> = ({ snapshot, role, csrfToken, t, onRefresh, onNotify }) => {
  const [anonymousGroupCode, setAnonymousGroupCode] = useState("FARMER-SYN-10");
  const [reqGrams, setReqGrams] = useState("1000");
  const [draftId, setDraftId] = useState<string | null>(null);
  const [draftSummary, setDraftSummary] = useState<Record<string, unknown> | null>(null);
  const [expectedRevision, setExpectedRevision] = useState<string>("1");
  const [approveIdemKey, setApproveIdemKey] = useState<string>("");
  const [approvalRes, setApprovalRes] = useState<Record<string, unknown> | null>(null);

  const canWrite = role === "coordinator" || role === "administrator";
  const activeSeasonId = snapshot?.seasons[0]?.season_id ?? "sea-1";
  const activeVarietyId = snapshot?.varieties[0]?.variety_id ?? "var-1";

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
      onNotify(t("distribution.request_registered", "Seasonal demand request registered."));
    } catch (err) {
      onNotify(err instanceof Error ? err.message : t("distribution.request_failed", "Request creation failed"), true);
    }
  }

  async function handleDraftM2() {
    try {
      const res = await vithaiApi.draftAllocation(csrfToken, {});
      setDraftId(res.proposalId);
      setDraftSummary(res.summary ?? res);
      setExpectedRevision(String(snapshot?.bank.global_revision ?? 1));
      setApproveIdemKey(`ui-ap-${res.proposalId}`);
      setApprovalRes(null);
      onNotify(t("distribution.draft_created", `M2 Max-Min allocation draft created (${res.proposalId}).`));
    } catch (err) {
      onNotify(err instanceof Error ? err.message : t("distribution.draft_failed", "M2 draft failed"), true);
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
      setApprovalRes(res);
      await onRefresh();
      onNotify(t("distribution.approved", "Allocation approved atomically; inventory and contractual loans updated."));
    } catch (err) {
      const msg = err instanceof Error ? err.message : t("distribution.approve_failed", "Allocation approval failed");
      setApprovalRes({ error: msg });
      onNotify(msg, true);
    }
  }

  return (
    <section id="tab-distribution" role="tabpanel" aria-label={t("nav.distribution", "Distribution & Loans")}>
      <div className="card">
        <h2>{t("distribution.register_request_title", "Register Seasonal Demand Request")}</h2>
        <form id="form-request" onSubmit={handleNewRequest} className="form-grid">
          <input
            id="inp-req-group"
            value={anonymousGroupCode}
            onChange={(e) => setAnonymousGroupCode(e.target.value)}
            aria-label={t("col.group_code", "Anonymous Group / Farmer Code")}
            required
          />
          <input
            id="inp-req-grams"
            type="number"
            step="1"
            min="1"
            value={reqGrams}
            onChange={(e) => setReqGrams(e.target.value)}
            aria-label={t("col.requested_g", "Requested Grams")}
            required
          />
          <button id="btn-register-request" className="btn" type="submit" disabled={!canWrite}>
            {t("action.register_request", "Register Request")}
          </button>
        </form>
        <table>
          <thead>
            <tr>
              <th>{t("col.group_code", "Group Code")}</th>
              <th>{t("col.requested_g", "Requested (g)")}</th>
              <th>{t("col.fulfilled_g", "Fulfilled (g)")}</th>
              <th>{t("col.remaining_g", "Remaining (g)")}</th>
              <th>{t("col.status", "Status")}</th>
            </tr>
          </thead>
          <tbody>
            {(snapshot?.requests ?? []).map((rq) => (
              <tr key={rq.request_id}>
                <td>{rq.anonymous_group_code}</td>
                <td>{rq.requested_grams.toLocaleString()}</td>
                <td>{(rq.fulfilled_grams ?? 0).toLocaleString()}</td>
                <td>{computeRemainingRequestGrams(rq).toLocaleString()}</td>
                <td><span className="badge">{rq.request_status}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="card">
        <h2>{t("distribution.m2_title", "Live Astra M2 Max-Min Allocation & Approval")}</h2>
        <div className="toolbar">
          <button id="btn-draft-m2" className="btn" type="button" onClick={handleDraftM2} disabled={!canWrite}>
            {t("action.draft_allocation", "Run Astra M2 Allocation Draft")}
          </button>
          <input
            id="inp-m2-expected-rev"
            type="number"
            step="1"
            min="0"
            value={expectedRevision}
            onChange={(e) => setExpectedRevision(e.target.value)}
            aria-label={t("distribution.expected_rev_aria", "Expected Global Revision")}
            style={{ width: 96 }}
          />
          <input
            id="inp-m2-idem-key"
            value={approveIdemKey}
            onChange={(e) => setApproveIdemKey(e.target.value)}
            placeholder={t("distribution.idem_key_placeholder", "Approval Idempotency-Key")}
            aria-label={t("distribution.idem_key_aria", "Approval Idempotency Key")}
            style={{ maxWidth: 220 }}
          />
          <button id="btn-approve-m2" className="btn btn-secondary" type="button" onClick={handleApproveM2} disabled={!canWrite || !draftId}>
            {t("action.approve_allocation", "Approve Draft")} ({draftId ?? "none"})
          </button>
        </div>
        {draftSummary && <pre id="m2-draft-result" style={{ overflowX: "auto", fontSize: "0.82rem" }}>{JSON.stringify(draftSummary, null, 2)}</pre>}
        {approvalRes && <pre id="m2-approval-result" style={{ overflowX: "auto", fontSize: "0.82rem" }}>{JSON.stringify(approvalRes, null, 2)}</pre>}
      </div>

      <div className="card">
        <h2>{t("distribution.loans_title", "Active Contractual Loans")}</h2>
        <table>
          <thead>
            <tr>
              <th>{t("col.loan_id", "Loan ID")}</th>
              <th>{t("col.issued_g", "Issued (g)")}</th>
              <th>{t("col.contractual_due_g", "Contractual Due (g)")}</th>
              <th>{t("col.credited_g", "Credited (g)")}</th>
              <th>{t("col.waived_g", "Waived (g)")}</th>
              <th>{t("col.outstanding_g", "Remaining Due (g)")}</th>
              <th>{t("col.status", "Status")}</th>
            </tr>
          </thead>
          <tbody>
            {(snapshot?.loans ?? []).map((ln) => (
              <tr key={ln.loan_id}>
                <td>{ln.loan_id}</td>
                <td>{ln.issued_grams.toLocaleString()}</td>
                <td>{ln.contractual_due_grams.toLocaleString()}</td>
                <td>{(ln.credited_grams ?? 0).toLocaleString()}</td>
                <td>{ln.waived_grams.toLocaleString()}</td>
                <td>{computeOutstandingLoanGrams(ln).toLocaleString()}</td>
                <td><span className="badge">{ln.loan_status}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="card" id="v08-policy-gate-card">
        <h3>{t("policy.gated_title", "Gated Unapproved Operational Policies")}</h3>
        <p>{t("policy.gated_desc", "Ordinary return settlement (C05) and cumulative partial allocation (B-PART) remain fail-closed pending Project Lead policy approval.")}</p>
        <div className="toolbar">
          <button className="btn btn-secondary" type="button" disabled aria-disabled="true" title={t("policy.c05_locked_title", "Blocked pending C05 Project Lead approval")}>
            {t("policy.c05_locked", "Production C05 Return Settlement (Locked — Policy Approval Required)")}
          </button>
          <button className="btn btn-secondary" type="button" disabled aria-disabled="true" title={t("policy.bpart_locked_title", "Blocked pending B-PART Project Lead approval")}>
            {t("policy.bpart_locked", "Production B-PART Partial Allocation (Locked — Policy Approval Required)")}
          </button>
        </div>
      </div>
    </section>
  );
};
