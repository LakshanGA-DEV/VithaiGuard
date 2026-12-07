# Candidate extension: cumulative allocation and exact repayment quantum

Status: independently executed synthetic research candidate; NOT approved, NOT wired into ledger_bridge, and NOT a change to the original Astra engine.

## Why the existing contract blocks subsequent allocation rounds

Astra M2 accepts fresh requests and requested grams, not previously issued quantities. Reusing the original demand can over-issue. Substituting outstanding grams changes the denominator of the fairness objective. The integrated bridge detects requests with existing issues and refuses to calculate another allocation rather than making that decision silently.

Example: original demand (6, 3), already issued (3, 0), additional supply 2. On remaining demand (3, 3), equal proportional issue (1, 1) yields cumulative ratios (4/6, 1/3), worst 1/3. Cumulative max-min issues (0, 2), yielding ratios (3/6, 2/3), worst 1/2. The candidate optimizes cumulative service, not just service in the new round.

## Candidate mathematics

For each active request i, D_i is the immutable original requested mass, Y_i the already-issued physical mass, M_i the approved cumulative minimum, and u the approved issue quantum in grams. Additional issue is x_i*u with integer x_i. Require 0 <= Y_i <= D_i and 0 <= M_i <= D_i. Bounds on x_i: ceil(max(0,M_i-Y_i)/u) <= x_i <= floor((D_i-Y_i)/u).

For eligible unreserved lot masses A_j and fixed reserve R, the available number of issue units is the lesser of floor(max(0,sum(A_j)-R)/u) and sum(floor(A_j/u)). Do not subtract commitments twice. Each assigned issue unit must fit in a single prequalified lot. Upstream eligibility, date, reserve and commitment review must occur before this function.

Lexicographic objective: maximize minimum_i (Y_i+u*x_i)/D_i, then maximize sum(x_i), then lexicographically maximize additional issue ordered by received order and stable ID. Infeasibility is explicit. An empty request set has null fairness; fully served requests have no remaining capacity. Exact rational feasibility search and deterministic remainder distribution, with no floating-point rounding. Lot assignment uses earliest expiry then lot ID, with missing expiry last.

## Exact contractual repayment

The original Neon ledger stores each per-lot loan obligation as integer grams. With repayment multiplier n/d in reduced form, exact obligation needs an issued mass divisible by d/gcd(n,d). Candidate quantum is lcm(packet_grams_or_1, d/gcd(n,d)). Example: 3 g packet and 3/2 repayment ratio gives a 6 g issue quantum; issuing 3 g alone would imply 4.5 g contractual debt. This can leave otherwise distributable seed unused and changes the feasible set. Alternatives include reviewed grouped loan terms or an explicitly approved rounding rule. Do not silently select any option. Current bridge rejects nonintegral debt before any write.

## Actual verification

- `tests/test_partial_candidate.py`: eight passing test methods; includes exhaustive comparison with independent brute-force enumeration on 2,632 cases (1,136 infeasible, 1,496 feasible), zero mismatches; 144 fresh-request cases match the unchanged Astra M2 engine exactly for the tested objective/tie ordering. Counts are nested within the test methods; not independent field observations.
- `evidence/partial_candidate_grid.json`: separate repeat of the bounded grid.
- Tests cover minima, fragmentation, prior issue validation, full/empty requests and repayment quantum.

Limits: small development grid only; no independent final holdout, no empirical fairness claim, no full-scale performance guarantee, no automatic partial-request database update. Candidate scope includes a shared issue unit within a variety, no alternative variety substitution, no arbitrary priority weights. Approval must explicitly define which fulfilled/denied/partial requests remain active, cancellation and reversal behavior, cumulative minima, original request revision handling, and UI explanations. Then define versioned DTOs, snapshot fields and postconditions; verify actual ledger-derived prior-issue totals and service transactions. Astra's accepted fresh-request M2 remains unchanged. Neon can review this candidate; only escalate to Astra if a material mathematical ambiguity persists.
