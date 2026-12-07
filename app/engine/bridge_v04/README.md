# VithaiGuard Independent Integration Bridge v0.4

**Status:** synthetic-only, isolated integration proof. Not the production application, a frozen specification, or authorization to implement/deploy. The project lead and coordinators have not yet approved the operational policy decisions.

This package joins the **unchanged** Astra `1.0.0-review` mathematical reference engine (8 schemas and explanation catalogue) to the **unchanged** Neon `0.2.1-provisional` SQLite DDL. The simplified Neon v0.3.0 lab is not a schema replacement. The bridge is a reference and acceptance aid for Neon, not a second independent full-stack implementation.

## Run locally

Tested on Linux with CPython 3.13.5, SQLite and jsonschema (exact versions in `evidence/environment.json`). Astra's reference requires jsonschema 4.26.0; no SciPy, NumPy, web server, browser, or external runtime network dependency is used by the bridge. Installation may need internet or a pre-populated wheelhouse; native Mac/Windows execution remains unverified.

```sh
python3 -m venv .venv
# macOS/Linux:
source .venv/bin/activate
python -m pip install -r requirements.txt
python verify_manifest.py
python -m unittest discover -s tests -p 'test_*.py' -v
python run_original_journeys.py
python demo.py
```

Verify checksums before running. Test execution may create `__pycache__` and overwrite generated journey evidence; these are not source changes. Use a fresh extracted copy to preserve the supplied evidence. Never run against a real operational database. All tests create disposable synthetic fixtures. Python asserts are not used for operational enforcement in the bridge; tests use unittest assertions.

## Components

- `ledger_bridge.py`: dated eligibility and immutable snapshot projection; reserve/simulation/conservation preview; allocation draft persistence; atomic approve-and-apply with loan creation, idempotency, stale-state checks, audit and revision. Real-mode DB is rejected. Trusted test Actor and decision clock are not actual authentication.
- `engine_boundary.py`, `engine_worker.py`, `bridge_semantics.py`: typed wire validation, bounded subprocess with deadline, source and input/output hashes, independent arithmetic and semantic checks. Max-min optimality is checked using a separate exact rational certificate, not an engine-internal call.
- `c05_candidate/`: **separate, in-memory-only** proof for deferred debt credit after quality assessment; does not change the accepted ledger DDL. Candidate disables legacy receipt writes and general bridge access, holds all received mass, and is not an approved migration or release policy.
- `tests/`: synthetic integration, semantic, C05, and process-interruption tests.
- `acceptance_baseline/`: unchanged earlier v0.1 journey expectations and checker. `run_original_journeys.py` runs supported cases only and marks remaining cases blocked; no expected result is changed to force a pass.
- `demo.py`: produces a compact actual transaction and preview trace on a temporary synthetic fixture.
- `docs/`: proposed freeze decisions, mapping and handoff, limitations and verification traceability.
- `upstream/`: byte-identical selected input files. See `evidence/source_manifest.json` for verification against original ZIPs.

## Boundaries that must stay visible

The bridge is deliberately conservative. It supports one active season and variety per allocation, fresh open requests, fixed reserves, exact repayment per lot assignment, reviewed current quality, and no ordinary reserve override. It refuses partial-request continuation, ambiguous policies, unsupported in-transit openings and packet-constrained simulation. M4 is a read-only shortlist, not an operational commitment or withdrawal. Actual plot availability and planting windows are unverified. The C05 proof does not implement actual quality-based physical release, split-lot decisions, destructive sampling/loss disposition or legacy migration. No live HTTP authentication, import service, encryption, full offline browser test, migration, field validation, or competition eligibility verification is claimed.

**Do not merge this package into production as-is.** Neon should adopt the proven mapping and postconditions, replace test-only roles and clocks with trusted service boundaries, resolve the explicitly listed decisions, preserve v0.2.1 invariants, and seek Project Lead approval. The independent acceptance owner must verify the actual product afterward. Astra need not repeat its work.

## Additional independent candidate

`partial_candidate/` and `docs/PARTIAL_AND_REPAYMENT_CANDIDATE.md` contain a separately executed cumulative-fairness and repayment-quantum experiment. It does not change the original engine or enable partial approval in the bridge. See `evidence/partial_candidate_grid.json` and the final test log. The eight candidate test methods bring the combined suite to 64 methods, which include bounded exhaustive comparisons; do not sum nested case counts as distinct tests.
