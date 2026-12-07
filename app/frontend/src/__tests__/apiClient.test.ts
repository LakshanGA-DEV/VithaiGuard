import { describe, expect, it } from "vitest";
import { interpolateTemplate } from "../i18n/useLocale";
import { computeOutstandingLoanGrams, computeRemainingRequestGrams } from "../components/DashboardWorkspace";
import { buildConservationPreviewPayload, buildSimulationPreviewPayload } from "../components/PlanningWorkspace";

describe("VithaiGuard v0.8.1 Frontend Helpers & DTO Builders", () => {
  it("interpolates Astra bilingual explanation parameters", () => {
    const out = interpolateTemplate(
      "RESERVE_BINDING: reserve {reserveGrams} g for {varietyId}",
      { reserveGrams: 5000, varietyId: "var-1" }
    );
    expect(out).toBe("RESERVE_BINDING: reserve 5000 g for var-1");
  });

  it("computes remaining unfulfilled demand and remaining unpaid loan balance", () => {
    expect(
      computeRemainingRequestGrams({
        request_id: "r1",
        seed_bank_id: "b1",
        season_id: "sea-1",
        variety_id: "var-1",
        anonymous_group_code: "GRP-1",
        received_order: 1,
        requested_grams: 1000,
        approved_min_grams: 0,
        request_date_local: "2026-12-03",
        request_status: "FULFILLED_PARTIAL",
        created_at_utc: "2026-12-03T00:00:00Z",
        fulfilled_grams: 600,
      })
    ).toBe(400);

    expect(
      computeOutstandingLoanGrams({
        loan_id: "l1",
        seed_bank_id: "b1",
        season_id: "sea-1",
        request_id: "r1",
        lot_id: "lot-1",
        issued_grams: 1000,
        contractual_due_grams: 1500,
        credited_grams: 500,
        waived_grams: 200,
        loan_status: "PARTIALLY_SETTLED",
        issue_date_local: "2026-12-03",
        due_date_local: "2027-06-03",
      })
    ).toBe(800);
  });

  it("builds exact backend-compatible M1 simulation and M4 conservation DTOs", () => {
    const sim = buildSimulationPreviewPayload({
      seasonId: "sea-1",
      varietyId: "var-1",
      randomSeed: 319,
      numPaths: 60,
      horizonSeasons: 2,
    });
    expect(sim.openingReceiptsInTransit).toBe(false);
    expect(sim.scenario.randomSeed).toBe(319);
    expect(sim.scenario.exogenousShockSpec.states[0].stateId).toBe("base");

    const cons = buildConservationPreviewPayload({
      targetSeasonId: "sea-1",
      varietyId: "var-1",
      sourceLotId: "lot-1",
      windowDaysRemaining: 45,
      netPlotSlots: 2,
    });
    expect(cons.targetSeasonId).toBe("sea-1");
    expect(cons.netPlotSlots).toBe(2);
    expect(cons.sources["var-1"].sourceLotId).toBe("lot-1");
  });
});
