# Master specification review — decision candidate, not approval

## Authority and gate

1. Mathematical behavior: Astra `1.0.0-review` M1–M4 plus exact wire schemas and reason/warning catalogue. Numerical acceptance is bounded; no new math changes to upstream.
2. Ledger: Neon `0.2.1-provisional` SQL and stronger invariants. Do not replace with the simplified v0.3.0 lab. v0.3.1 or newer correction package was not available in this session.
3. Transport/application: Neon owns final OpenAPI, HTTP authentication and frontend. Existing v0.2.1 API contract still has missing schemas; v0.3.0 lab regressions not yet confirmed fixed.
4. Integration: this v0.4 bridge demonstrates a synthetic service boundary and candidate C05 alternative. It is not the production implementation or release gate.
5. Release: explicit lead approval, target hardware, real coordinator feedback, data permissions, scientific claims and RIDE organizer rules remain separate gates. December 31 is an internal planning cutoff only.

## C01–C10 decision ledger

| ID | Proposed resolution for synthetic MVP | Evidence from this bridge | Remaining decision / owner |
|---|---|---|---|
| C01 | `/v1` route family; stable typed errors, request and response definitions | Python service operations mapped, not HTTP | Neon completes OpenAPI delta, aligns routes, and tests actual handlers. Lead approval. |
| C02 | Fixed integer grams, bank/variety/season policy version, no ordinary override | M2/M3 DTO mapping, commitment and reserve arithmetic; changed policy invalidates drafts | Lead approves prototype policy; coordinator sets field floor. Cross-season obligations need explicit local rule. |
| C03 | Physical mass, dated quality evidence, eligibility and viable proxy separate | Independently projects and compares SQL view; expiry date itself excluded; latest test and active criteria used | Lead and coordinator review thresholds and handling of conservation-only lots. |
| C04 | Loopback, single-use token, local role session, CSRF/Origin/Host; trusted server clock | Test Actor role rejection, synthetic mode; not actual auth | Neon corrects IA-L01/03 and authentication implementation, lead approves key handling and backup policy. |
| C05 | Propose acceptance-time credit, physical intake immediately held, pending != excess; immutable acceptance event | Separate in-memory candidate, old schema gap reproduced, no double posting | Lead/coordinator policy decision. Neon reviews schema and migration, sample/loss/release, partial acceptance, excess handling, pending/overdue statuses. |
| C06 | Atomic approve-and-apply; stable idempotency fingerprint, stale rejection | Six exception-injection points, concurrent writers, process-exit recovery; no unapproved modification path | Lead freeze, Neon HTTP handlers, global revision increments for all writes, production idempotency and role checks. |
| C07 | Physical synthetic/real DB separation | Bridge rejects real-mode database; baseline provenance guards retained | Real application import, backup/restore, export, data-origin isolation acceptance still required. |
| C08 | Normative Astra reason/warning codes and typed factors; separate adapter diagnostics | Eight schema validation; allocation/reserve/simulation/conservation semantic checks and diagnostics | Neon localizes catalogue. A01 commitment-only deficit warning remains a documented catalogue gap; use distinct adapter diagnostic pending approval. |
| C09 | Exact integer MAX_MIN proposed default; optional PROPORTIONAL with explicit path; received order then stable ID; packets single-lot | Exact optimality certificate, tie and FEFO checks, packet fragmentation fixture | Lead approves objective/tie rule. Remainder debt when split across lots needs approved policy (bridge rejects fractional due). |
| C10 | Immutable snapshot + full state fingerprint, versioned schema/engine and runtime provenance | Worker manifest, same-date snapshot, policy binding and stale detection | Neon defines final storage envelope and cross-language serialization. Python canonicalization is not a universal standard. |

## Integration blockers found, beyond mathematical handoff

- **B-RET / P0:** Original `return_receipts` enforces `applied_to_contract_grams + excess_grams = received_grams` and is immutable. A pending 5,000 g receipt with 0 credit and 0 excess cannot be represented truthfully. Candidate additive intake/decision proof is separate, not approved; explicit policy and migration needed. Do not store pending as actual excess.
- **B-PART / P0:** What does fairness mean on later allocations to partially fulfilled requests? Resetting requested quantity or minima changes the denominator and can over-issue. Bridge fails closed. Proposed option for review: cumulative fulfilled plus new allocation divided by original approved demand, additional minima based on cumulative already-issued quantities. This changes M2 and needs approved contract/verification before support. Alternatively close the allocation round and explicitly create a new, reviewed request with new scope; never silently reset obligations. Neither option is approved.
- **B-TERMS / P0:** Bank multiplier may be rational. An aggregate exact repayment may split into fractional per-lot loan amounts. Current ledger requires every issued loan's due to be an exact gram. Bridge rejects unrepresentable assignments before writes. Recommend explicit per-assignment integer compatibility, or a reviewed grouped contractual obligation model; no silent rounding.
- **B-OPEN / P0 for general M1:** Opening transit and scheduled harvest are unsupported by engine. Pending receipt/settlement history is not safely projectable under existing schema. Bridge refuses these openings and whole-packet mode for M1 because the single-variety aggregate simulation does not model lot/packet fragmentation. Either expose the narrow scope honestly or approve model extension.
- **B-PLOT / P0 for actual regeneration:** M4 shortlist uses a selected source lot, positive window and explicit net plot units. Plot availability, planting calendar, cross-season floor and regeneration-only stock policy need operational approval. Zero days blocked pending explicit convention. No commitment/withdrawal applied by bridge.
- **B-SNAPSHOT / P0:** Dated quality and physical balance must use a single server-local decision date within a transaction. Stale checks cannot rely solely on global revision until every service mutation increments it. Bridge also fingerprints relevant bank state. Whole-bank fingerprint is intentionally conservative and may invalidate drafts for unrelated changes; optimize only after measuring and preserving correctness.
- **B-HTTP / P0:** IA-L01–05 and incomplete API payload schemas remain to be verified against corrected application. This package is not a competing FastAPI server.
- **B-SEC / P0:** Test role and clock are not authentication; actual launcher, Origin/Host, sessions, CSRF, import limits and backup encryption key management need implementation and independent tests. Audit hashes detect some corruption only; privileged tampering is not prevented.
- **B-FIELD / Release:** No coordinator-validated bank policy, actual records, official competition circular, native package verification, or independent holdout results. No empirical performance or impact claim.

## Recommended approval sequence

Lead approves provisional synthetic decisions C01–C10 and scope, not real agricultural policy; Neon integrates approved contract and corrects P0 operational paths; independent workstream verifies actual service, desktop and browser; only then prepare a release candidate. The restricted bridge may be used as test evidence now without authorizing production. Do not ask Astra for new research: escalation only for a mathematically coupled extension or unresolved normative code semantics.

### Executable evidence added for B-PART / B-TERMS

The isolated `partial_candidate` now demonstrates cumulative max-min with an exact per-lot issue quantum, 2,632 exhaustive development cases and 144 fresh-scope comparisons with Astra. See `PARTIAL_AND_REPAYMENT_CANDIDATE.md`. This is a tested option, not a resolution by fiat: both blockers remain open until the lead selects the policy and the versioned application contract and actual transaction path are verified.
