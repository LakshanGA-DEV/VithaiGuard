#!/usr/bin/env python3
"""VithaiGuard v0.9.1 — independent property checks for the pinned Astra 1.0.0-review engine.

Exercises the unchanged reference engine (M2 allocation, M3 reserve) on randomised
synthetic inputs and compares it with brute-force enumeration and the written
contract in engine/bridge_v04/upstream/astra/MATHEMATICAL_CONTRACTS.md.

Uses development seed 20261207 only. Reserved scientific holdout seeds 1000-1099
are not used. Needs only the standard library plus jsonschema (engine dependency).
"""

from __future__ import annotations

import itertools
import random
import sys
import unittest
from fractions import Fraction
from pathlib import Path

ASTRA = Path(__file__).resolve().parents[1] / "engine" / "bridge_v04" / "upstream" / "astra"
sys.path.insert(0, str(ASTRA))
import reference_engine as engine  # noqa: E402

DEV_SEED = 20261207
CASES = 400


def allocation_payload(rng: random.Random, objective: str, packet: int | None) -> dict:
    lots = [
        {
            "lotId": f"lot{i}",
            "eligibleUnreservedGrams": rng.randint(0, 12),
            "expiryDateLocal": None,
            "qualityCurrentPassed": True,
        }
        for i in range(rng.randint(1, 3))
    ]
    requests = []
    for i in range(rng.randint(1, 3)):
        demand = rng.randint(1, 8)
        requests.append(
            {
                "requestId": f"r{i}",
                "anonymousGroupCode": f"g{i}",
                "receivedOrder": i + 1,
                "requestedGrams": demand,
                "approvedMinGrams": rng.choice([0, 0, 0, rng.randint(0, demand)]),
            }
        )
    variety = {"varietyId": "v", "enforceWholePackets": packet is not None}
    if packet is not None:
        variety.update(packetGramsNum=packet, packetGramsDen=1)
    return {
        "contractVersion": "1.0.0-review",
        "snapshotRevision": 1,
        "seedBankId": "SYN01",
        "seasonId": "s",
        "asOfDate": "2026-12-07",
        "allocationObjective": objective,
        "variety": variety,
        "eligibleLots": lots,
        "reservePolicy": {"policyVersion": 1, "policyMode": "FIXED_GRAMS", "reserveGrams": rng.randint(0, 10)},
        "tieBreakRule": "RECEIVED_ORDER",
        "requests": requests,
    }


def brute_maxmin(demand, lower, upper, cap, unit):
    """Best (min ratio, total units) over all integer vectors, or None if infeasible."""
    best = None
    for x in itertools.product(*[range(lo, hi + 1) for lo, hi in zip(lower, upper)]):
        if sum(x) > cap:
            continue
        key = (min(Fraction(a * unit, d) for a, d in zip(x, demand)), sum(x))
        if best is None or key > best:
            best = key
    return best


class TestReserveM3(unittest.TestCase):
    def test_reserve_identities(self) -> None:
        rng = random.Random(DEV_SEED)
        for _ in range(CASES):
            e, c, r = rng.randint(0, 50), rng.randint(0, 50), rng.randint(0, 50)
            out = engine.evaluate(
                "reserve",
                {"contractVersion": "1.0.0-review", "policyVersion": 1, "eligibleMassGrams": e, "committedGrams": c, "reserveGrams": r},
            )
            free = max(0, e - c)
            with self.subTest(e=e, c=c, r=r):
                self.assertEqual(out["protectedGrams"], min(r, free))
                self.assertEqual(out["allocatableSurplusGrams"], max(0, free - r))
                self.assertEqual(out["preExistingReserveDeficitGrams"], r - min(r, free))
                self.assertEqual(out["commitmentDeficitGrams"], max(0, c - e))
                # Protected plus surplus never exceeds free stock, and equals it when free stock is at least R.
                self.assertLessEqual(out["protectedGrams"] + out["allocatableSurplusGrams"], free)
                if free >= r:
                    self.assertEqual(out["protectedGrams"] + out["allocatableSurplusGrams"], free)


class TestAllocationM2(unittest.TestCase):
    def check_common(self, d: dict, out: dict, unit: int) -> None:
        stock = sum(l["eligibleUnreservedGrams"] for l in d["eligibleLots"])
        reserve = d["reservePolicy"]["reserveGrams"]
        issued = sum(line["recommendedGrams"] for line in out["lines"])
        # Reserve is never allocated.
        self.assertLessEqual(issued, max(0, stock - reserve))
        req = {r["requestId"]: r for r in d["requests"]}
        lot_cap = {l["lotId"]: l["eligibleUnreservedGrams"] for l in d["eligibleLots"]}
        per_req: dict[str, int] = {}
        per_lot: dict[str, int] = {}
        for a in out["lotAssignments"]:
            self.assertGreater(a["assignedGrams"], 0)
            self.assertEqual(a["assignedGrams"] % unit, 0)
            per_req[a["requestId"]] = per_req.get(a["requestId"], 0) + a["assignedGrams"]
            per_lot[a["lotId"]] = per_lot.get(a["lotId"], 0) + a["assignedGrams"]
        for lot, used in per_lot.items():
            self.assertLessEqual(used, lot_cap[lot])
        for line in out["lines"]:
            g = line["recommendedGrams"]
            self.assertEqual(g % unit, 0)
            self.assertLessEqual(g, req[line["requestId"]]["requestedGrams"])
            self.assertEqual(per_req.get(line["requestId"], 0), g)
            if out["status"] in ("FEASIBLE", "OPTIMAL"):
                self.assertGreaterEqual(g, req[line["requestId"]]["approvedMinGrams"])
        self.assertEqual(out["metrics"]["totalRecommendedGrams"], issued)
        self.assertEqual(out["metrics"]["unmetGrams"], sum(r["requestedGrams"] for r in d["requests"]) - issued)

    def run_cases(self, objective: str, packet: int | None) -> int:
        rng = random.Random(f"{DEV_SEED}-{objective}-{packet}")
        compared = 0
        for _ in range(CASES):
            d = allocation_payload(rng, objective, packet)
            unit = packet or 1
            out = engine.evaluate("allocation", d)
            with self.subTest(payload=d):
                self.check_common(d, out, unit)
                demand = [r["requestedGrams"] for r in d["requests"]]
                lower = [-(-r["approvedMinGrams"] // unit) for r in d["requests"]]
                upper = [q // unit for q in demand]
                stock = sum(l["eligibleUnreservedGrams"] for l in d["eligibleLots"])
                cap = min(
                    max(0, stock - d["reservePolicy"]["reserveGrams"]) // unit,
                    sum(l["eligibleUnreservedGrams"] // unit for l in d["eligibleLots"]),
                )
                best = brute_maxmin(demand, lower, upper, cap, unit)
                if best is None:
                    self.assertEqual(out["status"], "INFEASIBLE")
                    self.assertEqual(out["lotAssignments"], [])
                    continue
                self.assertNotEqual(out["status"], "INFEASIBLE")
                if out["solverPath"] == "EXACT_MAX_MIN":
                    x = [line["recommendedGrams"] // unit for line in out["lines"]]
                    got = (min(Fraction(a * unit, q) for a, q in zip(x, demand)), sum(x))
                    self.assertEqual(got, best, "engine result is not max-min optimal")
                    compared += 1
        return compared

    def test_max_min_bulk_matches_brute_force(self) -> None:
        self.assertGreater(self.run_cases("MAX_MIN", None), 0)

    def test_max_min_packets_matches_brute_force(self) -> None:
        self.assertGreater(self.run_cases("MAX_MIN", 2), 0)

    def test_proportional_invariants(self) -> None:
        self.run_cases("PROPORTIONAL", None)


if __name__ == "__main__":
    unittest.main(verbosity=2)
