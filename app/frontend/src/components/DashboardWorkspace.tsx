import React, { useEffect, useState } from "react";
import { vithaiApi } from "../api/client";
import type { LoanRecord, OperationalSnapshot, SeedRequestRecord } from "../types/api";
import { Icon } from "./icons";

type Translate = (k: string, fb?: string, params?: Record<string, string | number>) => string;

/** One completed shortage simulation (Astra M1), kept in memory so the dashboard can show it. */
export interface SimulationRun {
  id: string;
  varietyId: string;
  seasonId: string;
  seed: number;
  numPaths: number;
  ranAtIso: string;
  result: Record<string, unknown>;
}

interface Props {
  snapshot: OperationalSnapshot | null;
  simulationRuns?: SimulationRun[];
  t: Translate;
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

/** Dashboard figures are shown in kilograms; records elsewhere keep exact grams. */
export function formatKg(grams: number): string {
  const kg = grams / 1000;
  const digits = Math.abs(kg) < 10 ? 2 : Math.abs(kg) < 100 ? 1 : 0;
  return `${kg.toLocaleString("en-IN", { maximumFractionDigits: digits })} kg`;
}

function num(v: unknown): number | null {
  return typeof v === "number" && Number.isFinite(v) ? v : null;
}

function asRecord(v: unknown): Record<string, unknown> | null {
  return v !== null && typeof v === "object" && !Array.isArray(v) ? (v as Record<string, unknown>) : null;
}

function pct(part: number, whole: number): number {
  return whole > 0 ? Math.round((part / whole) * 100) : 0;
}

/** Season whose date range contains the snapshot date, else the first season. */
export function currentSeasonId(snapshot: OperationalSnapshot): string | null {
  const day = snapshot.asOfDateLocal;
  const hit = snapshot.seasons.find(
    (s) => s.start_date_local && s.end_date_local && s.start_date_local <= day && day <= s.end_date_local
  );
  return (hit ?? snapshot.seasons[0])?.season_id ?? null;
}

const Gauge: React.FC<{ percent: number; label: string; tone: "good" | "warn" }> = ({ percent, label, tone }) => {
  const p = Math.max(0, Math.min(100, percent));
  const r = 52;
  const circ = Math.PI * r; // half circle
  return (
    <div className="gauge">
      <svg viewBox="0 0 140 84" width="180" height="108" role="img" aria-label={`${label}: ${p}%`}>
        <path d="M18 74 A52 52 0 0 1 122 74" className="gauge-track" />
        <path
          d="M18 74 A52 52 0 0 1 122 74"
          className={`gauge-fill gauge-${tone}`}
          strokeDasharray={`${(p / 100) * circ} ${circ}`}
        />
        <text x="70" y="62" textAnchor="middle" className="gauge-value">{p}%</text>
        <text x="70" y="80" textAnchor="middle" className="gauge-label">{label}</text>
      </svg>
    </div>
  );
};

const ForecastChart: React.FC<{ stats: Array<Record<string, unknown>>; t: Translate }> = ({ stats, t }) => {
  const closing = stats.map((s) => num(s.expectedClosingPhysicalGrams) ?? 0);
  const unmet = stats.map((s) => num(s.expectedUnfulfilledGrams) ?? 0);
  const maxV = Math.max(1, ...closing, ...unmet);
  const W = 560;
  const H = 220;
  const padL = 64;
  const padR = 48;
  const padB = 34;
  const plotW = W - padL - padR;
  const plotH = H - padB - 14;
  const x = (i: number) => padL + (stats.length === 1 ? plotW / 2 : (i * plotW) / (stats.length - 1));
  const y = (v: number) => 14 + plotH - (v / maxV) * plotH;
  const line = (vals: number[]) => vals.map((v, i) => `${i === 0 ? "M" : "L"}${x(i).toFixed(1)} ${y(v).toFixed(1)}`).join(" ");
  const area = (vals: number[]) => `${line(vals)} L${x(vals.length - 1).toFixed(1)} ${y(0)} L${x(0).toFixed(1)} ${y(0)} Z`;
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((f) => f * maxV);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label={t("dash.forecast_title", "Multi-Season Forecast")} className="forecast-chart">
      <defs>
        <linearGradient id="fc-green" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#34d399" stopOpacity="0.35" />
          <stop offset="1" stopColor="#34d399" stopOpacity="0" />
        </linearGradient>
      </defs>
      {ticks.map((v, i) => (
        <g key={i}>
          <line x1={padL} x2={W - padR} y1={y(v)} y2={y(v)} className="grid-line" />
          <text x={padL - 8} y={y(v) + 4} textAnchor="end" className="axis-text">{formatKg(v)}</text>
        </g>
      ))}
      <path d={area(closing)} fill="url(#fc-green)" />
      <path d={line(closing)} className="series-green" />
      <path d={line(unmet)} className="series-amber" />
      {stats.map((s, i) => (
        <g key={i}>
          <circle cx={x(i)} cy={y(closing[i])} r={4.5} className="dot-green" />
          <circle cx={x(i)} cy={y(unmet[i])} r={4.5} className="dot-amber" />
          <text x={x(i)} y={H - 12} textAnchor="middle" className="axis-text axis-strong">
            {t("dash.season_n", "Season +{n}", { n: (num(s.seasonOffset) ?? i) + 1 })}
          </text>
        </g>
      ))}
    </svg>
  );
};

export const DashboardWorkspace: React.FC<Props> = ({ snapshot, simulationRuns = [], t }) => {
  const [reserve, setReserve] = useState<Record<string, unknown> | null>(null);
  const revision = snapshot?.bank.global_revision;
  const bankId = snapshot?.bank.seed_bank_id;

  useEffect(() => {
    if (!bankId) {
      setReserve(null);
      return;
    }
    let live = true;
    vithaiApi
      .getReservePreview()
      .then((r) => {
        if (live) setReserve(r);
      })
      .catch(() => {
        if (live) setReserve(null);
      });
    return () => {
      live = false;
    };
  }, [bankId, revision]);

  if (!snapshot) {
    return (
      <section id="tab-dashboard" role="tabpanel" aria-label={t("nav.dashboard", "Dashboard")}>
        <div className="card empty-state">
          <Icon name="sprout" size={28} />
          <p>{t("dashboard.auth_prompt", "Authenticate to load live operational inventory and seed bank metrics.")}</p>
        </div>
      </section>
    );
  }

  // Live ledger figures (integer grams)
  const totalPhysical = snapshot.lots.reduce((a, l) => a + l.physical_mass_grams, 0);
  const usable = snapshot.lots.reduce((a, l) => a + l.eligible_unreserved_grams, 0);
  const regenReserved = snapshot.lots.reduce((a, l) => a + (l.committed_regen_reserved_grams ?? 0), 0);
  const openRequests = snapshot.requests.filter((r) => computeRemainingRequestGrams(r) > 0);
  const openDemand = openRequests.reduce((a, r) => a + computeRemainingRequestGrams(r), 0);
  const loansDue = snapshot.loans.reduce((a, l) => a + computeOutstandingLoanGrams(l), 0);
  const heldLots = snapshot.lots.filter((l) => l.distribution_eligibility !== "ELIGIBLE");
  const untestedLots = snapshot.lots.filter((l) => l.quality_test_status !== "PASSED");
  const seasonId = currentSeasonId(snapshot);
  const reserveTotal = snapshot.reserves
    .filter((r) => (seasonId === null || r.season_id === seasonId) && (r.is_active === undefined || Number(r.is_active) === 1))
    .reduce((a, r) => a + (num(r.reserve_grams) ?? 0), 0);
  const aboveReserve = Math.max(0, usable - reserveTotal);
  const shortfall = Math.max(0, openDemand - aboveReserve);
  const maxLot = Math.max(1, ...snapshot.lots.map((l) => l.physical_mass_grams));

  // Astra M3 reserve check (planning default variety and season)
  const m3in = asRecord(reserve?.input);
  const m3 = asRecord(reserve?.result);
  const target = num(m3in?.reserveGrams);
  const protectedG = num(m3?.protectedGrams);
  const allocatable = num(m3?.allocatableSurplusGrams);
  const reservePct = target !== null && protectedG !== null ? (target > 0 ? pct(protectedG, target) : 100) : null;
  const reserveOk = reservePct !== null && reservePct >= 100;

  // Latest simulations (Astra M1)
  const latest = simulationRuns[0];
  const latestStats = (latest && Array.isArray(latest.result.perSeasonStats) ? latest.result.perSeasonStats : [])
    .map(asRecord)
    .filter((s): s is Record<string, unknown> => s !== null);
  const latestRisk = latest ? num(latest.result.horizonAnyShortageProb) : null;
  const varietyName = (id: string) => snapshot.varieties.find((v) => v.variety_id === id)?.name_en ?? id;

  return (
    <section id="tab-dashboard" role="tabpanel" aria-label={t("nav.dashboard", "Dashboard")} className="dash">
      <div className="dash-kpis" id="kpi-container">
        <div className="dash-kpi tone-green">
          <span className="dash-kpi-icon"><Icon name="sprout" size={26} /></span>
          <div>
            <div className="dash-kpi-label">{t("dash.usable_seed", "Total Usable Seed")}</div>
            <div className="dash-kpi-value" title={`${usable.toLocaleString("en-IN")} g`}>{formatKg(usable)}</div>
            <div className="dash-kpi-sub">{t("dash.of_physical", "of {total} physical", { total: formatKg(totalPhysical) })}</div>
          </div>
        </div>
        <div className="dash-kpi tone-teal">
          <span className="dash-kpi-icon"><Icon name="shield" size={26} /></span>
          <div>
            <div className="dash-kpi-label">{t("dash.reserve_stock", "Reserve Stock")}</div>
            <div className="dash-kpi-value" title={`${reserveTotal.toLocaleString("en-IN")} g`}>{formatKg(reserveTotal)}</div>
            <div className="dash-kpi-sub">{t("dash.pct_of_usable", "{pct}% of usable seed", { pct: pct(reserveTotal, usable) })}</div>
          </div>
        </div>
        <div className="dash-kpi tone-amber">
          <span className="dash-kpi-icon"><Icon name="demand" size={26} /></span>
          <div>
            <div className="dash-kpi-label">{t("dash.open_demand", "Open Demand")}</div>
            <div className="dash-kpi-value" title={`${openDemand.toLocaleString("en-IN")} g`}>{formatKg(openDemand)}</div>
            <div className="dash-kpi-sub">{t("dash.requests_count", "{count} open requests", { count: openRequests.length })}</div>
          </div>
        </div>
        <div className={`dash-kpi ${shortfall > 0 ? "tone-red" : "tone-green"}`}>
          <span className="dash-kpi-icon"><Icon name={shortfall > 0 ? "warning" : "check"} size={26} /></span>
          <div>
            <div className="dash-kpi-label">{t("dash.shortfall_now", "Shortfall at Current Stock")}</div>
            <div className="dash-kpi-value" title={`${shortfall.toLocaleString("en-IN")} g`}>{formatKg(shortfall)}</div>
            <div className="dash-kpi-sub">{t("dash.shortfall_hint", "Demand minus seed available above the reserve")}</div>
          </div>
        </div>
      </div>

      <div className="dash-row dash-row-2">
        <div className="card dpanel">
          <div className="panel-head">
            <Icon name="chart" />
            <div>
              <h2>{t("dash.forecast_title", "Multi-Season Forecast")}</h2>
              <p className="panel-sub">{t("dash.forecast_sub", "Latest shortage simulation (M1): mean closing stock and unmet demand per season")}</p>
            </div>
          </div>
          {latestStats.length > 0 ? (
            <>
              <ForecastChart stats={latestStats} t={t} />
              <div className="legend">
                <span><i className="sw sw-green" />{t("dash.closing_stock", "Mean closing stock")}</span>
                <span><i className="sw sw-amber" />{t("dash.unmet", "Mean unmet demand")}</span>
                <span className="legend-note">{varietyName(latest.varietyId)} · {latest.seasonId}</span>
              </div>
            </>
          ) : (
            <div className="empty-state"><Icon name="info" /><p>{t("dash.no_simulation", "No simulation yet. Run a shortage simulation in Planning & Conservation to see the forecast here.")}</p></div>
          )}
        </div>

        <div className="card dpanel">
          <div className="panel-head">
            <Icon name="scale" />
            <div>
              <h2>{t("dash.scenarios_title", "Scenario Comparison")}</h2>
              <p className="panel-sub">{t("dash.scenarios_sub", "Your last three simulation runs")}</p>
            </div>
          </div>
          {simulationRuns.length > 0 ? (
            <div className="scenario-grid">
              {simulationRuns.slice(0, 3).map((run, idx) => {
                const risk = num(run.result.horizonAnyShortageProb);
                const ci = Array.isArray(run.result.horizonWilsonCi95) ? run.result.horizonWilsonCi95.map(num) : [];
                const tone = risk === null ? "tone-teal" : risk >= 0.5 ? "tone-red" : risk > 0 ? "tone-amber" : "tone-green";
                return (
                  <div key={run.id} className={`scenario-card ${tone} ${idx === 0 ? "is-latest" : ""}`}>
                    <div className="scenario-name">{varietyName(run.varietyId)}</div>
                    <div className="scenario-meta">{run.seasonId} · seed {run.seed} · {run.numPaths} paths</div>
                    <div className="scenario-risk">{risk === null ? "—" : `${Math.round(risk * 100)}%`}</div>
                    <div className="scenario-meta">{t("dash.shortage_risk", "Shortage risk (any season)")}</div>
                    {ci.length === 2 && ci[0] !== null && ci[1] !== null && (
                      <div className="scenario-ci">{t("dash.ci95", "95% interval")}: {Math.round(ci[0] * 100)}–{Math.round(ci[1] * 100)}%</div>
                    )}
                  </div>
                );
              })}
            </div>
          ) : (
            <div className="empty-state"><Icon name="info" /><p>{t("dash.no_simulation", "No simulation yet. Run a shortage simulation in Planning & Conservation to see the forecast here.")}</p></div>
          )}
        </div>
      </div>

      <div className="dash-row dash-row-3">
        <div className="card dpanel">
          <div className="panel-head">
            <Icon name="gauge" />
            <div>
              <h2>{t("dash.reserve_title", "Reserve & Allocation Impact")}</h2>
              <p className="panel-sub">{t("dash.reserve_scope", "Planning default variety and season")}</p>
            </div>
          </div>
          {reservePct !== null ? (
            <div className="reserve-body">
              <Gauge percent={reservePct} label={t("dash.reserve_health", "Reserve Health")} tone={reserveOk ? "good" : "warn"} />
              <dl className="kv">
                <dt>{t("dash.reserve_target", "Reserve target")}</dt><dd>{formatKg(target ?? 0)}</dd>
                <dt>{t("dash.reserve_protected", "Protected now")}</dt><dd>{formatKg(protectedG ?? 0)}</dd>
                <dt>{t("dash.allocatable", "Available to allocate")}</dt><dd>{formatKg(allocatable ?? 0)}</dd>
                <dt>{t("kpi.open_loans", "Open Seed Loans")}</dt><dd>{formatKg(loansDue)}</dd>
              </dl>
              <span className={`badge ${reserveOk ? "badge-eligible" : "badge-quarantined"} reserve-status`}>
                {reserveOk ? t("dash.status_adequate", "Adequate") : t("dash.status_at_risk", "At risk")}
              </span>
            </div>
          ) : (
            <div className="empty-state"><Icon name="info" /><p>{t("dashboard.auth_prompt", "Authenticate to load live operational inventory and seed bank metrics.")}</p></div>
          )}
        </div>

        <div className="card dpanel">
          <div className="panel-head">
            <Icon name="regen" />
            <div><h2>{t("dash.regen_title", "Regeneration Outlook")}</h2></div>
          </div>
          <div className="meter-list">
            <div className="meter">
              <div className="meter-row"><span>{t("kpi.regen_reserved", "Committed Regeneration Reserved")}</span><strong>{formatKg(regenReserved)}</strong></div>
              <div className="meter-bar"><i className="fill-green" style={{ width: `${pct(regenReserved, totalPhysical)}%` }} /></div>
            </div>
            <div className="meter">
              <div className="meter-row"><span>{t("kpi.held_lots", "Held / Quarantined Lots")}</span><strong>{heldLots.length} / {snapshot.lots.length}</strong></div>
              <div className="meter-bar"><i className="fill-amber" style={{ width: `${pct(heldLots.length, snapshot.lots.length)}%` }} /></div>
            </div>
            <div className="meter">
              <div className="meter-row"><span>{t("dash.lots_need_test", "Lots awaiting a quality test")}</span><strong>{untestedLots.length}</strong></div>
              <div className="meter-bar"><i className="fill-teal" style={{ width: `${pct(untestedLots.length, snapshot.lots.length)}%` }} /></div>
            </div>
          </div>
        </div>

        <div className="card dpanel">
          <div className="panel-head">
            <Icon name="bulb" />
            <div><h2>{t("dash.insights_title", "Key Insights")}</h2></div>
          </div>
          <ul className="insights">
            {reservePct !== null && (
              reserveOk ? (
                <li><Icon name="check" className="ok" />{t("dash.insight_reserve_ok", "Reserve is fully protected ({protected} of {target}).", { protected: formatKg(protectedG ?? 0), target: formatKg(target ?? 0) })}</li>
              ) : (
                <li><Icon name="warning" className="warn" />{t("dash.insight_reserve_low", "Reserve is short by {gap}.", { gap: formatKg(Math.max(0, (target ?? 0) - (protectedG ?? 0))) })}</li>
              )
            )}
            {shortfall > 0 ? (
              <li><Icon name="warning" className="warn" />{t("dash.insight_shortfall", "Open demand exceeds seed available above the reserve by {gap}.", { gap: formatKg(shortfall) })}</li>
            ) : (
              <li><Icon name="check" className="ok" />{t("dash.insight_no_shortfall", "Current stock above the reserve covers all open demand.")}</li>
            )}
            {heldLots.length > 0 && (
              <li><Icon name="info" className="note" />{t("dash.insight_held", "Lots held or quarantined (cannot be issued): {count}.", { count: heldLots.length })}</li>
            )}
            {latestRisk !== null && (
              <li><Icon name="info" className="note" />{t("dash.insight_sim", "Latest simulation: {pct}% chance of a shortage in at least one season.", { pct: Math.round(latestRisk * 100) })}</li>
            )}
          </ul>
        </div>
      </div>

      <div className="dash-row dash-row-bottom">
        <div className="card dpanel">
          <h3>{t("dashboard.chart_title", "Physical vs. Eligible Unreserved Stock (Integer Grams)")}</h3>
          <svg viewBox="0 0 600 180" width="100%" height="180" role="img" aria-label={t("dashboard.chart_aria", "Inventory bar chart")}>
            {snapshot.lots.slice(0, 6).map((lot, idx) => {
              const x = 20 + idx * 95;
              const hPhys = Math.round((lot.physical_mass_grams / maxLot) * 120);
              const hElig = Math.round((lot.eligible_unreserved_grams / maxLot) * 120);
              return (
                <g key={lot.lot_id}>
                  <rect x={x} y={140 - hPhys} width={32} height={hPhys} rx={4} fill="#0891b2" />
                  <rect x={x + 36} y={140 - hElig} width={32} height={hElig} rx={4} fill="#34d399" />
                  <text x={x} y={160} fontSize="11" fill="#a9c4b8">{lot.lot_code}</text>
                </g>
              );
            })}
          </svg>
          <p className="kpi-label">{t("kpi.proxy_disclaimer", "Estimated Viability Proxy (Not Direct Physical Eligible Mass)")}</p>
        </div>

        <div className="card dpanel">
          <h3>{t("dashboard.recent_audit", "Recent Ledger Audit Events")} ({snapshot.auditEvents.length})</h3>
          <div className="table-scroll">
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
        </div>
      </div>
    </section>
  );
};
