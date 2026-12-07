# Neon integration handoff

Use CPython 3.12 and the pinned validation dependency. From the extracted package root:

```python
import json
from pathlib import Path
from reference_engine import evaluate
for module in ("simulation","allocation","reserve","conservation"):
    payload = json.loads(Path(f"golden_fixtures/{module}.json").read_text())
    result = evaluate(module, payload)
    print(module, result)
```

Run `python tests/run.py` for the essential suite. This refreshes TEST_RESULTS.json. Schema files ending in _input and _output are the wire definitions. Only evaluate is the supported public entry. Each call validates input and output; malformed payloads raise jsonschema.ValidationError or ValueError. Fail closed without posting anything. Unexpected engine errors propagate to the caller. Snapshot digest is SHA-256 of Python sorted-key, compact, UTF-8 JSON with non-ASCII characters preserved and nonfinite numbers rejected. Use the same serializer/number representation for replay; this is not a cross-language canonicalization standard.

|Call|What to supply|What to consume|
|---|---|---|
|reserve|Gross eligible, commitments, fixed floor and policy version|Surplus, protected quantity and separately named deficits|
|allocation|One variety, immutable lot availability, as-of date and current-quality flags, positive packet ratio if enabled, reviewed minima, floor, objective and tie rule|Status first, then per-request grams, per-lot assignments, unmet demand and reasons. Snapshot must be current before approval. Never apply infeasible or timed-out proposals.|
|simulation|Single variety, named shared-state law, opening cohorts, integer repayment terms and lag, commitments, withdrawal schedule, acceptance assumptions and yield|Path counts, horizon risk/interval and per-season means. Missing or failed paths produce null estimates. Precision warning leaves completed estimates visible.|
|conservation|One authoritative source lot per variety, latest quality state for decision date, threshold and reserve values, available plots|Admitted quantities are draft reservations; exceptions and skipped routine cases remain visible.|

### Targeted v0.2.1 differences
Six schemas retain the baseline entity names and principal fields. The engine version is 1.0.0-review. Eight schemas include a separate pure reserve pair. Allocation restricts policy to FIXED_GRAMS, makes the objective/date explicit and adds trusted quality eligibility for each lot. Seasonal rotation needs a separately approved ordering adapter and is excluded. Complete packet conversions must yield integer grams. Simulation retains the structured cohort and shock shapes; added acceptedFraction, variety binding, versioned floor, terms/lag, held stock, prior commitments, withdrawal schedule and yield make receipts and sowing executable. Per-season outputs and conservation result items are now closed typed shapes. Conservation adds the actual source lot and its available quantity. A shared code catalogue specifies typed explanationFactors; reasonCodes/warningCodes remain arrays of stable strings. Use catalogue parameters exactly; localize only the presentation. No database or HTTP schema edits.

### Mapping to Astra dependencies
DEP-A1 → simulation contracts and fixtures; A2 → allocation/reserve contracts, packet/max-min and infeasibility tests; A3 → conservation tiering, eligibility and capacity tests; A4 → pure module/DTO boundary and versioned adapter above, retaining the existing local architecture; A5 → golden inputs, exact prior fixtures and executed test report for this reference boundary; A6 → REASON_WARNING_CODES.json and schema-checked factors. Independent release and benchmark acceptance stay with their owners.

Producer preconditions: Verify bank/variety/season identity, integer ranges acceptable to the ledger, immutable revision, lot/date eligibility (including missing/stale assessments), active policy and commitment origins. Do not send a forecast as a physical receipt. Bind approved plot and biological criteria to the snapshot. Validate eligibility, balances and revision again before any separately authorized write. Never map a timeout to infeasible or approve a simulated transaction.

For A5 retain the existing constraint-matched FCFS, proportional and capped equal-share benchmark design, paired external shocks, policy-dependent receipts, path-level uncertainty and separate independent holdout. Existing dev seeds 100–119 and reserved evaluation seeds 1000–1099 remain separate from the golden-fixture smoke seed. No holdout was opened. For A4 the supported separable integer solver uses standard-library exact arithmetic; SciPy is unnecessary. M4 additionally requires windowDaysRemaining from the local planting calendar.
