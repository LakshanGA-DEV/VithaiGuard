import React, { useMemo, useState } from "react";
import { computeRemainingRequestGrams, currentSeasonId, type SimulationRun } from "./DashboardWorkspace";
import { vithaiApi } from "../api/client";
import type { ConservationPreviewDto, OperationalSnapshot, SimulationPreviewDto, SimulationShockStateDto, UserRole } from "../types/api";
import { Field, ResultCard, TechnicalDetails, asList, asNumber, asRecord, codeLabel, grams, lotCode, reasonText, varietyName, type Translate, errorText } from "./ui";

interface Props {
  snapshot: OperationalSnapshot | null;
  role: UserRole;
  csrfToken: string;
  t: Translate;
  onRefresh: () => Promise<void>;
  onNotify: (msg: string, isError?: boolean) => void;
  /** Receives each completed M1 simulation so the dashboard can show it. */
  onSimulationResult?: (run: SimulationRun) => void;
}

export function buildSimulationPreviewPayload(params: {
  seasonId: string;
  varietyId: string;
  randomSeed: number;
  numPaths: number;
  horizonSeasons: number;
  requestedGrams?: number;
  returnFraction?: number;
  lossFraction?: number;
  poorSeasonChance?: number;
  poorSeasonReturnFraction?: number;
}): SimulationPreviewDto {
  const {
    requestedGrams = 6000,
    returnFraction = 1.0,
    lossFraction = 0.0,
    poorSeasonChance = 0,
    poorSeasonReturnFraction = 0.5,
  } = params;
  const state = (stateId: string, probability: number, returned: number): SimulationShockStateDto => ({
    stateId,
    probability,
    requestedGrams,
    lossFraction,
    returnFraction: returned,
    acceptedFraction: 1.0,
    delaySeasons: 0,
  });
  const states: SimulationShockStateDto[] = [];
  if (poorSeasonChance < 1) states.push(state("base", 1 - poorSeasonChance, returnFraction));
  if (poorSeasonChance > 0) states.push(state("poor", poorSeasonChance, poorSeasonReturnFraction));
  return {
    seasonId: params.seasonId,
    varietyId: params.varietyId,
    openingReceiptsInTransit: false,
    scenario: {
      scenarioVersion: "LAB-DEVELOPMENT-ONLY",
      randomSeed: params.randomSeed,
      numPaths: params.numPaths,
      targetHalfWidth: 0.2,
      horizonSeasons: params.horizonSeasons,
      returnLagSeasons: 1,
      harvestPerWithdrawnGram: 2,
      exogenousShockSpec: { modelVersion: "IID_SHARED_STATE_V1", states },
    },
  };
}

export function buildConservationPreviewPayload(params: {
  targetSeasonId: string;
  varietyId: string;
  sourceLotId: string;
  windowDaysRemaining: number;
  netPlotSlots: number;
}): ConservationPreviewDto {
  return {
    targetSeasonId: params.targetSeasonId,
    sources: {
      [params.varietyId]: {
        sourceLotId: params.sourceLotId,
        windowDaysRemaining: params.windowDaysRemaining,
      },
    },
    netPlotSlots: params.netPlotSlots,
  };
}

const fraction = (percent: string) => Math.min(100, Math.max(0, Number(percent) || 0)) / 100;

export const PlanningWorkspace: React.FC<Props> = ({ snapshot, role, csrfToken, t, onRefresh, onNotify, onSimulationResult }) => {
  const [reserveData, setReserveData] = useState<Record<string, unknown> | null>(null);
  const [chosenReserveId, setChosenReserveId] = useState("");
  const [newReserve, setNewReserve] = useState("");
  const [simData, setSimData] = useState<Record<string, unknown> | null>(null);
  const [simFixed, setSimFixed] = useState(true);
  const [consData, setConsData] = useState<Record<string, unknown> | null>(null);
  const [selectedVarietyId, setSelectedVarietyId] = useState<string>("");
  const [selectedLotId, setSelectedLotId] = useState<string>("");
  const [seed, setSeed] = useState("319");
  const [nPaths, setNPaths] = useState("60");
  const [need, setNeed] = useState("6000");
  const [returnPct, setReturnPct] = useState("100");
  const [lossPct, setLossPct] = useState("0");
  const [poorChancePct, setPoorChancePct] = useState("0");
  const [poorReturnPct, setPoorReturnPct] = useState("50");
  const [netPlotSlots, setNetPlotSlots] = useState("2");
  const [windowDays, setWindowDays] = useState("45");

  const canWrite = role === "coordinator" || role === "administrator";
  const varieties = snapshot?.varieties ?? [];
  const lots = snapshot?.lots ?? [];
  const seasonId = (snapshot ? currentSeasonId(snapshot) : null) ?? "sea-1";

  const defaultVariety = useMemo(() => {
    const bulkVar = varieties.find((v) => v.enforce_whole_packets === 0);
    return bulkVar ?? varieties[0] ?? null;
  }, [varieties]);

  const activeVariety = varieties.find((v) => v.variety_id === selectedVarietyId) ?? defaultVariety;
  const varietyId = activeVariety?.variety_id ?? "var-1";
  const isM1Compatible = activeVariety ? activeVariety.enforce_whole_packets === 0 : false;

  const matchingLots = lots.filter((l) => l.variety_id === varietyId);
  const activeLot = matchingLots.find((l) => l.lot_id === selectedLotId) ?? matchingLots[0] ?? lots[0] ?? null;
  const sourceLotId = activeLot?.lot_id ?? "lot-1";

  const openNeed = (snapshot?.requests ?? [])
    .filter((r) => r.variety_id === varietyId)
    .reduce((a, r) => a + computeRemainingRequestGrams(r), 0);

  const reserveVarietyId = varieties.find((v) => v.variety_id === chosenReserveId)?.variety_id ?? varieties.find((v) => v.variety_id === "var-1")?.variety_id ?? varietyId;
  const savedReserve = (snapshot?.reserves ?? []).find((r) => r.variety_id === reserveVarietyId && r.season_id === seasonId && Number(r.is_active) === 1);

  async function saveReserve(e: React.FormEvent) {
    e.preventDefault();
    try {
      await vithaiApi.setReserve(csrfToken, {
        varietyId: reserveVarietyId,
        seasonId,
        reserveGrams: Number(newReserve),
        rationale: "Reserve set by the administrator in the app",
      });
      setNewReserve("");
      setReserveData(null);
      await onRefresh();
      onNotify(t("reserve.saved", "Reserve saved. It is protected from the next suggestion on."));
    } catch (err) {
      onNotify(errorText(t, err, t("reserve.save_failed", "Reserve could not be saved")), true);
    }
  }

  async function runReserveM3() {
    try {
      setReserveData(await vithaiApi.getReservePreview(reserveVarietyId, seasonId));
      onNotify(t("planning.m3_loaded", "Reserve check complete."));
    } catch (err) {
      onNotify(errorText(t, err, t("planning.m3_failed", "Reserve check failed")), true);
    }
  }

  async function runSimM1() {
    if (!isM1Compatible) {
      onNotify(t("planning.m1_packet_unsupported"), true);
      return;
    }
    try {
      const payload = buildSimulationPreviewPayload({
        seasonId,
        varietyId,
        randomSeed: Number(seed),
        numPaths: Number(nPaths),
        horizonSeasons: 2,
        requestedGrams: Math.round(Number(need)),
        returnFraction: fraction(returnPct),
        lossFraction: fraction(lossPct),
        poorSeasonChance: fraction(poorChancePct),
        poorSeasonReturnFraction: fraction(poorReturnPct),
      });
      const fixed = payload.scenario.exogenousShockSpec.states.length === 1;
      const res = await vithaiApi.previewSimulation(csrfToken, payload);
      setSimData(res);
      setSimFixed(fixed);
      const simResult = res.result;
      if (onSimulationResult && simResult !== null && typeof simResult === "object" && !Array.isArray(simResult)) {
        onSimulationResult({
          id: `${Date.now()}-${payload.scenario.randomSeed}`,
          varietyId,
          seasonId,
          seed: payload.scenario.randomSeed,
          numPaths: payload.scenario.numPaths,
          ranAtIso: new Date().toISOString(),
          fixedScenario: fixed,
          result: simResult as Record<string, unknown>,
        });
      }
      onNotify(t("planning.m1_done", "Forecast complete."));
    } catch (err) {
      onNotify(errorText(t, err, t("planning.m1_failed", "Forecast failed")), true);
    }
  }

  async function runConservationM4() {
    try {
      const payload = buildConservationPreviewPayload({
        targetSeasonId: seasonId,
        varietyId,
        sourceLotId,
        windowDaysRemaining: Number(windowDays),
        netPlotSlots: Number(netPlotSlots),
      });
      const res = await vithaiApi.previewConservation(csrfToken, payload);
      setConsData(res);
      onNotify(t("planning.m4_done", "Grow-out suggestion ready."));
    } catch (err) {
      onNotify(errorText(t, err, t("planning.m4_failed", "Grow-out suggestion failed")), true);
    }
  }

  const m3in = asRecord(reserveData?.input);
  const m3 = asRecord(reserveData?.result);
  const sim = asRecord(simData?.result);
  const ci = Array.isArray(sim.horizonWilsonCi95) ? sim.horizonWilsonCi95 : [];
  const risk = asNumber(sim.horizonAnyShortageProb);
  const cons = asRecord(consData?.result);
  const shortlist = asList(cons.admittedShortlist);

  return (
    <section id="tab-planning" role="tabpanel" aria-label={t("nav.planning", "Planning & Conservation")}>
      <div className="card">
        <h2>{t("reserve.title", "1. Is the emergency reserve safe?")}</h2>
        <p>{t("reserve.help", "Checks the seed kept aside for a bad season, for {variety}.", { variety: varietyName(t, varieties, reserveVarietyId) })}</p>
        <form onSubmit={saveReserve} className="form-grid">
          <Field label={t("forecast.variety", "Seed variety")}>
            <select id="sel-reserve-variety" value={reserveVarietyId} onChange={(e) => { setChosenReserveId(e.target.value); setReserveData(null); }}>
              {varieties.map((v) => <option key={v.variety_id} value={v.variety_id}>{v.variety_code} — {varietyName(t, varieties, v.variety_id)}</option>)}
            </select>
          </Field>
          <Field
            label={t("reserve.new_amount", "Always keep back (g)")}
            hint={savedReserve
              ? t("reserve.now", "Now: {grams}. Only an administrator can change it.", { grams: grams(savedReserve.reserve_grams) })
              : t("reserve.none", "Not set yet. This variety cannot be shared until an administrator sets it.")}
          >
            <input id="inp-reserve-grams" type="number" step="1" min="0" max="1000000000" value={newReserve} onChange={(e) => setNewReserve(e.target.value)} disabled={role !== "administrator"} required />
          </Field>
          <button id="btn-save-reserve" className="btn btn-secondary" type="submit" disabled={role !== "administrator" || newReserve === ""}>{t("reserve.save", "Save the reserve")}</button>
        </form>
        <button id="btn-preview-m3-reserve" className="btn" type="button" onClick={runReserveM3} disabled={role === "unauthenticated"}>
          {t("action.run_reserve", "Check the reserve")}
        </button>
        {reserveData && (
          <>
            <ResultCard
              tone={asNumber(m3.commitmentDeficitGrams) + asNumber(m3.preExistingReserveDeficitGrams) > 0 ? "bad" : "good"}
              title={t("reserve.result", "{protected} is protected in the reserve", { protected: grams(m3.protectedGrams) })}
            >
              <dl className="kv">
                <dt>{t("reserve.eligible", "Usable seed in store")}</dt><dd>{grams(m3in.eligibleMassGrams)}</dd>
                <dt>{t("dash.reserve_target", "Reserve target")}</dt><dd>{grams(m3in.reserveGrams)}</dd>
                <dt>{t("reserve.free", "Free to share this season")}</dt><dd>{grams(m3.allocatableSurplusGrams)}</dd>
                <dt>{t("reserve.deficit", "Shortage in the reserve")}</dt><dd>{grams(m3.commitmentDeficitGrams)}</dd>
              </dl>
            </ResultCard>
            <TechnicalDetails t={t} id="m3-reserve-result" data={reserveData} />
          </>
        )}
      </div>

      <div className="card">
        <h2>{t("forecast.title", "2. Could seed run short in coming seasons?")}</h2>
        <div className="form-grid">
          <Field label={t("forecast.variety", "Seed variety")}>
            <select
              id="sel-m1-variety"
              value={varietyId}
              onChange={(e) => {
                setSelectedVarietyId(e.target.value);
                setSelectedLotId("");
              }}
            >
              {varieties.map((v) => (
                <option key={v.variety_id} value={v.variety_id}>
                  {v.variety_code} — {varietyName(t, varieties, v.variety_id)} ({v.enforce_whole_packets === 0
                    ? t("planning.mode_nonpacket", "loose seed")
                    : t("planning.mode_packet", "whole packets, no forecast")})
                </option>
              ))}
            </select>
          </Field>
          <Field
            label={t("forecast.need", "Seed farmers will ask for each season (g)")}
            hint={openNeed > 0 ? t("forecast.open_requests", "Open requests now: {grams}", { grams: grams(openNeed) }) : undefined}
          >
            <input type="number" step="100" min="0" value={need} onChange={(e) => setNeed(e.target.value)} />
          </Field>
          <Field label={t("forecast.return", "Loans returned in a normal season (%)")}>
            <input type="number" min="0" max="100" value={returnPct} onChange={(e) => setReturnPct(e.target.value)} />
          </Field>
          <Field label={t("forecast.loss", "Stored seed lost each season (%)")}>
            <input type="number" min="0" max="100" value={lossPct} onChange={(e) => setLossPct(e.target.value)} />
          </Field>
          <Field label={t("forecast.poor_chance", "Chance of a poor season (%)")} hint={t("forecast.poor_hint", "0 means only the normal season is tested.")}>
            <input type="number" min="0" max="100" value={poorChancePct} onChange={(e) => setPoorChancePct(e.target.value)} />
          </Field>
          <Field label={t("forecast.poor_return", "Loans returned in a poor season (%)")}>
            <input type="number" min="0" max="100" value={poorReturnPct} disabled={fraction(poorChancePct) === 0} onChange={(e) => setPoorReturnPct(e.target.value)} />
          </Field>
        </div>
        <details className="tech">
          <summary>{t("forecast.advanced", "Advanced settings")}</summary>
          <div className="form-grid">
            <Field label={t("planning.seed_aria", "Random seed (same number repeats the same run)")}>
              <input type="number" step="1" value={seed} onChange={(e) => setSeed(e.target.value)} />
            </Field>
            <Field label={t("planning.paths_aria", "Number of trial runs")}>
              <input type="number" step="1" min="1" value={nPaths} onChange={(e) => setNPaths(e.target.value)} />
            </Field>
          </div>
        </details>

        {activeVariety && !isM1Compatible && (
          <div id="m1-packet-notice" className="alert alert-info" role="note">
            {t("planning.m1_packet_unsupported")}
          </div>
        )}
        {activeVariety && isM1Compatible && (
          <div id="m1-compatible-notice" className="alert alert-info" role="status">
            {t("planning.m1_nonpacket_ready")}
          </div>
        )}
        <button
          id="btn-preview-m1-sim"
          className="btn"
          type="button"
          onClick={runSimM1}
          disabled={!canWrite || !isM1Compatible}
          aria-disabled={!canWrite || !isM1Compatible}
        >
          {t("action.run_simulation", "Run the forecast")}
        </button>

        {simData && (
          <>
            <ResultCard
              tone={risk > 0 ? "bad" : "good"}
              title={
                simFixed
                  ? risk > 0
                    ? t("forecast.fixed_short", "Seed runs short under these assumptions")
                    : t("forecast.fixed_ok", "Seed is enough under these assumptions")
                  : t("forecast.risk", "{pct}% chance of running short in at least one season", { pct: Math.round(risk * 100) })
              }
            >
              <p>
                {simFixed
                  ? t("forecast.fixed_note", "One fixed scenario, not a probability")
                  : t("forecast.range", "Likely range: {low}% to {high}%", { low: Math.round(asNumber(ci[0]) * 100), high: Math.round(asNumber(ci[1]) * 100) })}
              </p>
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>{t("col.season", "Season")}</th>
                      <th>{t("forecast.closing", "Seed left at the end (average)")}</th>
                      <th>{t("forecast.unmet", "Requests not met (average)")}</th>
                      <th>{t("forecast.returned", "Seed returned (average)")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {asList(sim.perSeasonStats).map((s, i) => (
                      <tr key={i}>
                        <td>{t("dash.season_n", "Season +{n}", { n: (typeof s.seasonOffset === "number" ? s.seasonOffset : i) + 1 })}</td>
                        <td>{grams(Math.round(asNumber(s.expectedClosingPhysicalGrams)))}</td>
                        <td>{grams(Math.round(asNumber(s.expectedUnfulfilledGrams)))}</td>
                        <td>{grams(Math.round(asNumber(s.expectedActualReturnGrams)))}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="field-hint">{t("forecast.disclaimer", "A what-if preview from your assumptions, not a weather or yield prediction.")}</p>
            </ResultCard>
            <TechnicalDetails t={t} id="m1-sim-result" data={simData} />
          </>
        )}
      </div>

      <div className="card">
        <h2>{t("growout.title", "3. What should be grown again to keep the seed alive?")}</h2>
        <div className="form-grid">
          <Field label={t("growout.lot", "Take seed from lot")}>
            <select id="sel-m4-lot" value={sourceLotId} onChange={(e) => setSelectedLotId(e.target.value)}>
              {(matchingLots.length > 0 ? matchingLots : lots).map((l) => (
                <option key={l.lot_id} value={l.lot_id}>
                  {l.lot_code} — {t("balance.can_issue", "Can be given out")}: {grams(l.eligible_unreserved_grams)}
                </option>
              ))}
            </select>
          </Field>
          <Field label={t("planning.plots_aria", "Plots available")}>
            <input type="number" step="1" min="1" value={netPlotSlots} onChange={(e) => setNetPlotSlots(e.target.value)} />
          </Field>
          <Field label={t("planning.window_aria", "Days left to sow")}>
            <input type="number" step="1" min="1" value={windowDays} onChange={(e) => setWindowDays(e.target.value)} />
          </Field>
        </div>
        <button id="btn-preview-m4-cons" className="btn" type="button" onClick={runConservationM4} disabled={!canWrite}>
          {t("action.run_conservation", "Suggest what to grow")}
        </button>
        {consData && (
          <>
            <ResultCard
              tone={shortlist.length > 0 ? "good" : "info"}
              title={shortlist.length > 0 ? t("growout.result", "Suggested grow-out") : t("growout.none", "No grow-out can be suggested right now")}
            >
              <ul>
                {shortlist.map((x, i) => (
                  <li key={i}>
                    <strong>{varietyName(t, varieties, String(x.varietyId))}</strong>{" "}
                    <span className="badge">{codeLabel(t, x.tier)}</span>{" "}
                    {t("growout.line", "{plots} plot(s), set aside {grams} from lot {lot}", {
                      plots: asNumber(x.plots),
                      grams: grams(x.reservedGrams),
                      lot: lotCode(lots, String(x.sourceLotId)),
                    })}
                  </li>
                ))}
                {asList(cons.explanationFactors).map((f, i) => (
                  <li key={`why-${i}`}>{reasonText(t, f.code, { ...asRecord(f.params), varietyId: varietyName(t, varieties, String(asRecord(f.params).varietyId)) })}</li>
                ))}
              </ul>
              <p className="field-hint">{t("growout.note", "This is a suggestion only. No seed has been set aside.")}</p>
            </ResultCard>
            <TechnicalDetails t={t} id="m4-conservation-result" data={consData} />
          </>
        )}
      </div>
    </section>
  );
};
