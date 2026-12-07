import React from "react";
import type { LoanRecord, OperationalSnapshot, SeedRequestRecord } from "../types/api";

interface Props {
  snapshot: OperationalSnapshot | null;
  t: (k: string, fb?: string) => string;
}

export function computeRemainingRequestGrams(req: SeedRequestRecord): number {
  if (typeof req.remaining_grams === "number") {
    return Math.max(0, req.remaining_grams);
  }
  if (req.request_status === "FULFILLED_FULL" || req.request_status === "DENIED_SHORTAGE" || req.request_status === "CANCELLED") {
    return 0;
  }
  return Math.max(0, req.requested_grams - (req.fulfilled_grams ?? 0));
}

export function computeOutstandingLoanGrams(loan: LoanRecord): number {
  if (typeof loan.outstanding_grams === "number") {
    return Math.max(0, loan.outstanding_grams);
  }
  if (loan.loan_status === "SETTLED" || loan.loan_status === "WAIVED") {
    return 0;
  }
  return Math.max(0, loan.contractual_due_grams - (loan.credited_grams ?? 0) - loan.waived_grams);
}

export const DashboardWorkspace: React.FC<Props> = ({ snapshot, t }) => {
  if (!snapshot) {
    return <div className="card">{t("dashboard.auth_prompt", "Authenticate to load live operational inventory and seed bank metrics.")}</div>;
  }

  const totalPhysical = snapshot.lots.reduce((a, l) => a + l.physical_mass_grams, 0);
  const totalEligible = snapshot.lots.reduce((a, l) => a + l.eligible_unreserved_grams, 0);
  const totalRegenReserved = snapshot.lots.reduce((a, l) => a + (l.committed_regen_reserved_grams ?? 0), 0);
  const openDemand = snapshot.requests.reduce((a, r) => a + computeRemainingRequestGrams(r), 0);
  const activeLoansDue = snapshot.loans.reduce((a, l) => a + computeOutstandingLoanGrams(l), 0);
  const heldCount = snapshot.lots.filter((l) => l.distribution_eligibility !== "ELIGIBLE").length;
  const maxBar = Math.max(1, ...snapshot.lots.map((l) => l.physical_mass_grams));

  return (
    <section id="tab-dashboard" role="tabpanel" aria-label={t("nav.dashboard", "Dashboard")}>
      <div className="kpi-grid" id="kpi-container">
        <div className="kpi-card">
          <div className="kpi-label">{t("kpi.physical_mass", "Total Physical Mass")}</div>
          <div className="kpi-val">{totalPhysical.toLocaleString()} g</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">{t("kpi.eligible_stock", "Eligible Unreserved Stock")}</div>
          <div className="kpi-val">{totalEligible.toLocaleString()} g</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">{t("kpi.outstanding_demand", "Remaining Unfulfilled Demand")}</div>
          <div className="kpi-val">{openDemand.toLocaleString()} g</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">{t("kpi.open_loans", "Remaining Loan Obligations")}</div>
          <div className="kpi-val">{activeLoansDue.toLocaleString()} g</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">{t("kpi.regen_reserved", "Committed Regeneration Reserved")}</div>
          <div className="kpi-val">{totalRegenReserved.toLocaleString()} g</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">{t("kpi.held_lots", "Held / Quarantined Lots")}</div>
          <div className="kpi-val">{heldCount}</div>
        </div>
      </div>

      <div className="card">
        <h2>{t("dashboard.chart_title", "Physical vs. Eligible Unreserved Stock (Integer Grams)")}</h2>
        <svg viewBox="0 0 600 180" width="100%" height="180" role="img" aria-label={t("dashboard.chart_aria", "Inventory bar chart")}>
          {snapshot.lots.slice(0, 6).map((lot, idx) => {
            const x = 20 + idx * 95;
            const hPhys = Math.round((lot.physical_mass_grams / maxBar) * 120);
            const hElig = Math.round((lot.eligible_unreserved_grams / maxBar) * 120);
            return (
              <g key={lot.lot_id}>
                <rect x={x} y={140 - hPhys} width={32} height={hPhys} fill="#b5651d" />
                <rect x={x + 36} y={140 - hElig} width={32} height={hElig} fill="#2e5d34" />
                <text x={x} y={160} fontSize="11" fill="#2c241b">{lot.lot_code}</text>
              </g>
            );
          })}
        </svg>
        <p className="kpi-label">{t("kpi.proxy_disclaimer", "Estimated Viability Proxy (Not Direct Physical Eligible Mass)")}</p>
      </div>

      <div className="card">
        <h3>{t("dashboard.recent_audit", "Recent Ledger Audit Events")} ({snapshot.auditEvents.length})</h3>
        <table>
          <thead>
            <tr>
              <th>{t("audit.event_type", "Event")}</th>
              <th>{t("audit.entity", "Entity")}</th>
              <th>{t("audit.actor", "Actor")}</th>
              <th>{t("audit.timestamp", "Timestamp (UTC)")}</th>
            </tr>
          </thead>
          <tbody>
            {snapshot.auditEvents.slice(0, 8).map((ev, idx) => (
              <tr key={String(ev.event_id ?? idx)}>
                <td>{String(ev.event_type ?? "")}</td>
                <td>{String(ev.entity_id ?? "")}</td>
                <td>{String(ev.actor_id ?? "")}</td>
                <td>{String(ev.event_timestamp_utc ?? "")}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
};
