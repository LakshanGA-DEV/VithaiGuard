import { describe, expect, it } from "vitest";
import { computeVarietyBalances } from "../components/DashboardWorkspace";
import { buildSimulationPreviewPayload } from "../components/PlanningWorkspace";
import type { OperationalSnapshot } from "../types/api";

const snapshot = {
  varieties: [{ variety_id: "a" }, { variety_id: "b" }],
  lots: [
    { variety_id: "a", physical_mass_grams: 10000, eligible_unreserved_grams: 10000 },
    { variety_id: "b", physical_mass_grams: 0, eligible_unreserved_grams: 0 },
  ],
  reserves: [{ variety_id: "a", season_id: "s1", reserve_grams: 2000, is_active: 1 }],
  requests: [{ variety_id: "b", requested_grams: 3000, fulfilled_grams: 0, request_status: "OPEN" }],
} as unknown as OperationalSnapshot;

describe("stock by variety", () => {
  it("does not let spare seed of one variety hide a shortage of another", () => {
    const rows = computeVarietyBalances(snapshot, "s1");
    expect(rows.find((r) => r.varietyId === "a")?.shortfall).toBe(0);
    expect(rows.find((r) => r.varietyId === "b")?.shortfall).toBe(3000);
  });
});

describe("forecast assumptions", () => {
  const base = { seasonId: "s", varietyId: "v", randomSeed: 1, numPaths: 10, horizonSeasons: 2 };
  it("keeps the single fixed scenario by default", () => {
    const states = buildSimulationPreviewPayload(base).scenario.exogenousShockSpec.states;
    expect(states).toHaveLength(1);
    expect(states[0]).toMatchObject({ probability: 1, requestedGrams: 6000, returnFraction: 1, lossFraction: 0 });
  });
  it("splits into normal and poor seasons whose chances add to one", () => {
    const states = buildSimulationPreviewPayload({ ...base, poorSeasonChance: 0.3 }).scenario.exogenousShockSpec.states;
    expect(states.map((s) => s.stateId)).toEqual(["base", "poor"]);
    expect(states[0].probability + states[1].probability).toBeCloseTo(1, 12);
    expect(states[1].returnFraction).toBe(0.5);
  });
});
