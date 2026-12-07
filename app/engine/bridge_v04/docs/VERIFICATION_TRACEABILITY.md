# Verification traceability

All results are synthetic and refer to the isolated bridge and separately identified candidate modules. See raw evidence rather than treating method counts as independent observations.

| Requirement | Evidence |
|---|---|
| Preserve accepted upstream inputs | `source_manifest.json`: original archive checksums and copied bytes compared; original ZIPs unchanged |
| Exact typed computational boundary | `test_bridge.py`: schema, numerical result, malformed output, bounds, timeout and independent max-min tests |
| Actual M1–M4 mapping | `test_bridge.py`: dated projection, allocation, reserve arithmetic, simulation and conservation; `demo_trace.json` |
| Ledger and reserve correctness | `test_bridge.py`: expected actual balances, commitments and eligibility; original journeys IA-01, IA-09–11 |
| Stale results, atomic application, idempotency | `test_bridge.py`: changed reserve/quality/date/request, draft collision, transaction fault points, competing writers, duplicate keys; IA-02–06 |
| Interrupted process rollback | `test_crash_recovery.py`: actual child process termination and reopen/retry |
| Return settlement policy | `test_c05_candidate.py`: original schema limitation, separate additive candidate and invariants; IA-07 still blocked |
| Partial-request and repayment terms | `test_partial_candidate.py`: exact reference cases, fresh-scope matches; baseline refuses partial/fractional posting; IA-08 still blocked |
| Synthetic isolation | `test_bridge.py` and original DDL mode guard; IA-12 full import journey still blocked |
| Actual HTTP, browser, backup, platform packaging | Not tested; assigned to Neon and independent release acceptance |
| Real-world validation, official eligibility, independent holdout | Not established |

Original harness expected values unchanged. `original_journeys.json` records 9 PASS, 0 FAIL and 3 BLOCKED with explicit reasons. `original_journey_observations.json` contains actual observations for executed journeys. `initial_test_run.txt` preserves the initial failure: a duplicate-active-criteria setup was already rejected by SQL; the test expectation was corrected to assert that rejection. No weakening of the underlying guard. `integration_56_test_run.txt` preserves the successful intermediate combined run. `final_test_run.txt` records the complete suite including partial candidate.
