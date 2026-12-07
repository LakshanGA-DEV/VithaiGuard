# Neon integration handoff — use the executable proof, not a second algorithm

## Contract mapping

| Source / authoritative entity | Adapter DTO field | Derivation |
|---|---|---|
| `seed_banks.global_revision` | `snapshotRevision` | Immutable captured read revision; fingerprint entire relevant bank state at capture and recheck |
| `seed_varieties` | `varietyId`, `enforceWholePackets`, `packetGramsNum/Den` | Exact integer rational, positive and divisible into whole grams for packet mode |
| `stock_movements`, `seed_lots`, `quality_tests`, `conservation_criteria` | `eligibleLots` | Sum physical ledger, evaluate latest dated quality and expiry, subtract committed reservations once; compare v0.2.1 SQL view |
| `reserve_policies` | `reservePolicy.policyVersion`, `reserveGrams` | Exactly one active fixed policy for variety/season; preserve policy ID in binding |
| `seed_requests` | `requests` | Fresh open requests only in bridge; explicit already-issued checks and blocked continuation |
| `bank_policies` | `tieBreakRule`, repayment binding | Effective active policy; freeze terms at issue |
| `agricultural_seasons` | `seasonId`, `asOfDate`, due binding | Current active season; future due season selected and recorded; decision date from trusted server in production |
| `regeneration_reservations` | M1 opening commitment / withdrawal schedule | Commitments included in gross eligible; target season offset; block already-sown opening harvest |
| `loan_issues` + `return_receipts` | M1 opening cohort | Exact outstanding due minus waiver; bridge refuses existing receipt settlement history until C05 is resolved |
| Scenario assumption manifest | M1 state weights, seed, horizon, lag, yield | Explicit synthetic input; not learned or empirically calibrated |
| `conservation_criteria`, selected source lot | M4 candidates | Quality status, reviewed thresholds, net aggregate/source, fixed reserve; bind per-variety policy version in outer manifest |
| Calendar/plot input | M4 `windowDaysRemaining`, `availablePlotSlots` | Explicit positive-day and net-resource synthetic assumption; field review required |

## Boundary sequence

1. Authenticate and authorize in real HTTP layer; derive bank and local decision date from trusted service context, never client override.
2. Capture consistent SQLite read snapshot; check identity, data mode, active versions, limits, as-of dates. Do not use estimated viable mass as supply.
3. Validate wire input against Astra's actual schemas and semantic constraints. Store input digest exactly as Astra defines it (sorted-key compact UTF-8 Python JSON). Do not silently convert floats to integer grams.
4. Invoke the fixed engine in a controlled worker. Bound count, payload, elapsed time and process resources. The prototype uses subprocess wall deadline and static input/count bounds; production still needs memory/CPU/process-tree limits appropriate to target OS.
5. Independently verify output: snapshot/version/digest; exact quantities, demand and supply, reserve, packet indivisibility, FEFO, objective, tie rule; reconcile lot assignments and aggregate metrics. Verify simulation counts/interval and conservation capacity/classification. Do not apply a timeout, failure or infeasible output.
6. Recheck current state before persisting a draft. Persist the result, complete immutable input and binding, runtime versions and assumption metadata. Keep simulation and shortlist read-only unless separately approved workflows apply changes.
7. For allocation approval, recheck actor permissions, idempotency and expected revision. Replay identical committed request before stale check, reject changed payload. In a single `BEGIN IMMEDIATE` transaction recheck fingerprint, policy, dated eligibility, exact debt and output postconditions; create approval, physical movements, loans, request statuses, audit, new revision and idempotency record. Roll back everything on failure.
8. Use actual committed state to return response. No partial results, no retry-based double posting, no treating rejected/held mass as allocatable.

## What to reuse

- `bridge_semantics.py`: independent checks for candidate supported mathematical scope; integrate as validation, not replacement engine.
- `engine_boundary.py`: reference worker protocol and provenance capture. Improve dependency pinning, process limits, cancellation and structured error mapping in actual platform implementation.
- `ledger_bridge.py`: reference mapping and transaction order; adapt to actual service design and auth. `fault_hook` is test-only and must not be exposed through HTTP.
- `c05_candidate`: isolated experiment to inform approved return model. Do not run its SQL on actual DB; explicitly resolve B-RET and migration semantics first.
- `tests` and original journey mapping: preserve expected results and use new actual API adapter. No mock computation in real data.

## Error taxonomy recommendation (candidate only)

| Condition | Suggested HTTP | Rule |
|---|---|---|
| Invalid input/schema/units | 422 | Stable error code, field, locale key |
| Unauthenticated | 401 | No operational records |
| Unauthorized | 403 | No state mutation |
| Stale snapshot or idempotency conflict | 409 | Recompute / new operation key as appropriate |
| Unapproved/unsupported policy or opening state | 422 or 409 depending on state | Explain limitation; no fabricated estimate |
| Engine deadline | 504 or explicit job timeout | Not infeasible; no actionable result |
| Mathematically infeasible | 200 draft with status INFEASIBLE | No actionable assignments |
| Unexpected validation/engine error | 500 controlled envelope | No partial writes; no internal data leakage |

Final OpenAPI must define actual chosen responses and request schemas; these are suggestions, not a new competing frozen contract.

The separate `partial_candidate/` is an optional reviewed approach to B-PART and B-TERMS; see `PARTIAL_AND_REPAYMENT_CANDIDATE.md`. Do not merge its result into the approved fresh-request DTO or allow partial issuance based on it without a versioned policy decision and actual transactional tests.
