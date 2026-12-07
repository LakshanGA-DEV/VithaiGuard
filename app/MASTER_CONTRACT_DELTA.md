# VithaiGuard — Master Contract Delta (v0.5.0)

Reconciles `contracts/PROVISIONAL_OPENAPI.yaml`, Neon `0.2.1-provisional` DDL, Integration Bridge v0.4, and Astra `1.0.0-review` 8 normative JSON schemas.

| Contract Area | Upstream Baseline | Integrated Candidate v0.5.0 Behavior | Delta / Status |
| :--- | :--- | :--- | :--- |
| Database Schema | Neon `0.2.1-provisional` (20 tables, 128 triggers, 2 views) | Preserved intact; v0.3.0 simplified 15-table lab schema retired. | **ALIGNED** (zero invariant regression; `IA-L05` trigger enforced) |
| Mathematical Engine | Astra `1.0.0-review` M1–M4 + 8 schemas + 15 reason/warning codes | Executed unchanged via byte-identical `engine/bridge_v04/`. | **ALIGNED** (`56/56` manifest PASS) |
| M1 Reserve Preview | `GET /v1/planning/reserve/preview` | Live Bridge `reserve_preview()` over `v_lot_physical_balances`. | **ALIGNED** |
| M2 Allocation Draft & Approve | `POST /v1/planning/allocation/draft`, `POST /v1/planning/allocation/{id}/approve` | Live Bridge `draft_allocation()` & `apply_allocation()` with `Idempotency-Key` header & `expectedRevision` (`409` on stale). | **ALIGNED** (`IA-01`..`IA-06`, `IA-09`..`IA-11` PASS) |
| M3 Simulation Preview | `POST /v1/planning/simulation/preview` | Live Bridge `simulation_preview()` requiring explicit `openingReceiptsInTransit: false` and non-packet variety; rejects packet-enforced varieties with `422 SIMULATION_REJECTED`. | **ALIGNED** (aggregate boundary preserved) |
| M4 Conservation Preview | `POST /v1/planning/conservation/preview` | Live Bridge `conservation_preview()` requiring explicit `sources` (`sourceLotId`, `windowDaysRemaining > 0`) and `netPlotSlots`. | **ALIGNED** (`B-PLOT` 0-day convention remains blocked) |
| Return Settlement (`C05`) | `POST /v1/returns` | Fails closed with `422 UNAPPROVED_POLICY_C05` until Project Lead approves `C05`. | **BLOCKED_BY_POLICY** (`IA-07` BLOCKED) |
| Partial Continuation (`B-PART`) | Allocation re-drafting | Cumulative fairness denominator not activated in live app; isolated proof remains in `bridge_v04/partial_candidate/`. | **BLOCKED_BY_POLICY** (`IA-08` BLOCKED) |
| Import Provenance (`IA-12`) | `POST /v1/imports/preview`, `POST /v1/imports/commit` | Enforces `db_mode` provenance isolation (rejects `SYNTHETIC_FIXTURE` in `REAL_OPERATIONAL` with `422`), rejects PII columns (`422`), and neutralizes CSV formulas on export. | **IMPLEMENTED** (`IA-12` PASS over HTTP) |
| Security & Session (`IA-L01..L03`) | Localhost desktop architecture | Authenticated sessions required on `/v1/snapshot`, read-only `asOfDate`, strict loopback `Host`/`Origin` + `X-VG-CSRF`, zero hardcoded default credentials. | **HARDENED** |
| Pydantic Compatibility | Pydantic 2 target + v0.3 patch | Native Pydantic 2 compatibility in `backend/app.py` with clean Pydantic 1.x fallback for offline sandbox. | **ALIGNED** |
