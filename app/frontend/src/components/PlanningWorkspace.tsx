import React, { useMemo, useState } from "react";
import type { SimulationRun } from "./DashboardWorkspace";
import { vithaiApi } from "../api/client";
import type { ConservationPreviewDto, OperationalSnapshot, SimulationPreviewDto, UserRole } from "../types/api";

interface Props {
  snapshot: OperationalSnapshot | null;
  role: UserRole;
  csrfToken: string;
  t: (k: string, fb?: string) => string;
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
}): SimulationPreviewDto {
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
      exogenousShockSpec: {
        modelVersion: "IID_SHARED_STATE_V1",
        states: [
          {
            stateId: "base",
            probability: 1.0,
            requestedGrams: 6000,
            lossFraction: 0.0,
            returnFraction: 1.0,
            acceptedFraction: 1.0,
            delaySeasons: 0,
          },
        ],
      },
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

export const PlanningWorkspace: React.FC<Props> = ({ snapshot, role, csrfToken, t, onNotify, onSimulationResult }) => {
  const [reserveData, setReserveData] = useState<Record<string, unknown> | null>(null);
  const [simData, setSimData] = useState<Record<string, unknown> | null>(null);
  const [consData, setConsData] = useState<Record<string, unknown> | null>(null);
  const [selectedVarietyId, setSelectedVarietyId] = useState<string>("");
  const [selectedLotId, setSelectedLotId] = useState<string>("");
  const [seed, setSeed] = useState("319");
  const [nPaths, setNPaths] = useState("60");
  const [netPlotSlots, setNetPlotSlots] = useState("2");
  const [windowDays, setWindowDays] = useState("45");

  const canWrite = role === "coordinator" || role === "administrator";
  const varieties = snapshot?.varieties ?? [];
  const lots = snapshot?.lots ?? [];
  const seasonId = snapshot?.seasons[0]?.season_id ?? "sea-1";

  const defaultVariety = useMemo(() => {
    const bulkVar = varieties.find((v) => v.enforce_whole_packets === 0);
    return bulkVar ?? varieties[0] ?? null;
  }, [varieties]);

  const activeVariety =
    varieties.find((v) => v.variety_id === selectedVarietyId) ?? defaultVariety;
  const varietyId = activeVariety?.variety_id ?? "var-1";
  const isM1Compatible = activeVariety ? activeVariety.enforce_whole_packets === 0 : false;

  const matchingLots = lots.filter((l) => l.variety_id === varietyId);
  const activeLot =
    matchingLots.find((l) => l.lot_id === selectedLotId) ?? matchingLots[0] ?? lots[0] ?? null;
  const sourceLotId = activeLot?.lot_id ?? "lot-1";

  async function runReserveM3() {
    try {
      setReserveData(await vithaiApi.getReservePreview());
      onNotify(t("planning.m3_loaded", "Loaded Astra M3 fixed emergency reserve preview."));
    } catch (err) {
      onNotify(err instanceof Error ? err.message : t("planning.m3_failed", "M3 reserve preview failed"), true);
    }
  }

  async function runSimM1() {
    if (!isM1Compatible) {
      onNotify(
        t(
          "planning.m1_packet_unsupported",
          "Astra M1 aggregate simulation does not model whole-packet fragmentation. Select a non-packet bulk variety or launch --demo-profile m1-nonpacket-demo."
        ),
        true
      );
      return;
    }
    try {
      const payload = buildSimulationPreviewPayload({
        seasonId,
        varietyId,
        randomSeed: Number(seed),
        numPaths: Number(nPaths),
        horizonSeasons: 2,
      });
      const res = await vithaiApi.previewSimulation(csrfToken, payload);
      setSimData(res);
      const simResult = res.result;
      if (onSimulationResult && simResult !== null && typeof simResult === "object" && !Array.isArray(simResult)) {
        onSimulationResult({
          id: `${Date.now()}-${payload.scenario.randomSeed}`,
          varietyId,
          seasonId,
          seed: payload.scenario.randomSeed,
          numPaths: payload.scenario.numPaths,
          ranAtIso: new Date().toISOString(),
          result: simResult as Record<string, unknown>,
        });
      }
      onNotify(t("planning.m1_done", "Executed Astra M1 multi-season shortage simulation."));
    } catch (err) {
      onNotify(err instanceof Error ? err.message : t("planning.m1_failed", "M1 simulation failed"), true);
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
      onNotify(t("planning.m4_done", "Computed Astra M4 conservation priorities and regeneration recommendations."));
    } catch (err) {
      onNotify(err instanceof Error ? err.message : t("planning.m4_failed", "M4 conservation preview failed"), true);
    }
  }

  return (
    <section id="tab-planning" role="tabpanel" aria-label={t("nav.planning", "Planning & Conservation")}>
      <div className="card">
        <h2>{t("planning.title", "Astra M1–M4 Live Decision Support (Unchanged 1.0.0-review Engine)")}</h2>

        <div className="toolbar">
          <select
            id="sel-m1-variety"
            value={varietyId}
            onChange={(e) => {
              setSelectedVarietyId(e.target.value);
              setSelectedLotId("");
            }}
            aria-label={t("planning.variety_select_aria", "Target Variety for M1 and M4")}
            style={{ maxWidth: 320 }}
          >
            {varieties.map((v) => (
              <option key={v.variety_id} value={v.variety_id}>
                {v.variety_code} — {v.name_en} ({v.enforce_whole_packets === 0
                  ? t("planning.mode_nonpacket", "Non-Packet Bulk · M1 Compatible")
                  : t("planning.mode_packet", "Whole-Packet Enforced · M1 Unsupported")})
              </option>
            ))}
          </select>

          <select
            id="sel-m4-lot"
            value={sourceLotId}
            onChange={(e) => setSelectedLotId(e.target.value)}
            aria-label={t("planning.lot_select_aria", "Source Lot for M4 Conservation")}
            style={{ maxWidth: 240 }}
          >
            {(matchingLots.length > 0 ? matchingLots : lots).map((l) => (
              <option key={l.lot_id} value={l.lot_id}>
                {l.lot_code} ({l.eligible_unreserved_grams} g)
              </option>
            ))}
          </select>
        </div>

        {activeVariety && !isM1Compatible && (
          <div id="m1-packet-notice" className="alert alert-info" role="note" style={{ marginBottom: 12 }}>
            {t(
              "planning.m1_packet_unsupported",
              "Astra M1 aggregate simulation does not model whole-packet fragmentation. Select a non-packet bulk variety or launch --demo-profile m1-nonpacket-demo."
            )}
          </div>
        )}

        {activeVariety && isM1Compatible && (
          <div id="m1-compatible-notice" className="alert alert-info" role="status" style={{ marginBottom: 12 }}>
            {t(
              "planning.m1_nonpacket_ready",
              "Non-packet synthetic bulk variety selected — compatible with Astra M1 multi-season aggregate shortage simulation."
            )}
          </div>
        )}

        <div className="toolbar">
          <button id="btn-preview-m3-reserve" className="btn" type="button" onClick={runReserveM3} disabled={role === "unauthenticated"}>
            {t("action.run_reserve", "Run M3 Fixed Reserve Preview")}
          </button>
          <input type="number" step="1" value={seed} onChange={(e) => setSeed(e.target.value)} aria-label={t("planning.seed_aria", "M1 Simulation Seed")} style={{ width: 96 }} />
          <input type="number" step="1" value={nPaths} onChange={(e) => setNPaths(e.target.value)} aria-label={t("planning.paths_aria", "M1 Simulation Paths")} style={{ width: 96 }} />
          <button
            id="btn-preview-m1-sim"
            className="btn"
            type="button"
            onClick={runSimM1}
            disabled={!canWrite || !isM1Compatible}
            aria-disabled={!canWrite || !isM1Compatible}
          >
            {t("action.run_simulation", "Run Astra M1 Shortage Preview")}
          </button>
          <input type="number" step="1" min="1" value={netPlotSlots} onChange={(e) => setNetPlotSlots(e.target.value)} aria-label={t("planning.plots_aria", "M4 Net Plot Slots")} style={{ width: 84 }} />
          <input type="number" step="1" min="1" value={windowDays} onChange={(e) => setWindowDays(e.target.value)} aria-label={t("planning.window_aria", "M4 Window Days")} style={{ width: 84 }} />
          <button id="btn-preview-m4-cons" className="btn btn-secondary" type="button" onClick={runConservationM4} disabled={!canWrite}>
            {t("action.run_conservation", "Run Astra M4 Conservation Shortlist")}
          </button>
        </div>
        {reserveData && <pre id="m3-reserve-result" style={{ overflowX: "auto", fontSize: "0.82rem" }}>{JSON.stringify(reserveData, null, 2)}</pre>}
        {simData && <pre id="m1-sim-result" style={{ overflowX: "auto", fontSize: "0.82rem" }}>{JSON.stringify(simData, null, 2)}</pre>}
        {consData && <pre id="m4-conservation-result" style={{ overflowX: "auto", fontSize: "0.82rem" }}>{JSON.stringify(consData, null, 2)}</pre>}
      </div>
    </section>
  );
};
