# VithaiGuard v0.8.7 — Release Acceptance Gate v0.7 (91-Item Traceability Matrix)

Source matrix: `VithaiGuard_Release_Acceptance_Gate_v0.7.zip/requirements_matrix.json` (all 91 items preserved).
Candidate identity: **VithaiGuard `0.8.7-synthetic-candidate`** (continuing from `v0.8.6` `SHA-256: b91eb7c4421e2bd61b103acc9adf33f57006c1e88b419fb1f46f0dadbb0305e0`).

| # | ID | Category / Group | Summary | v0.8.7 Status | Evidence Pointer |
|---|---|---|---|---|---|
| 1 | `IA-01` | product | Plan and apply | **PASS** | `evidence/HTTP_ACCEPTANCE_RESULTS.json`, `evidence/INDEPENDENT_PRODUCT_CLOSURE_GATE_v1_0.json` (54/54) |
| 2 | `IA-02` | product | Replay | **PASS** | `evidence/HTTP_ACCEPTANCE_RESULTS.json`, `evidence/INDEPENDENT_PRODUCT_CLOSURE_GATE_v1_0.json` (54/54) |
| 3 | `IA-03` | product | Idempotency collision | **PASS** | `evidence/HTTP_ACCEPTANCE_RESULTS.json`, `evidence/INDEPENDENT_PROBE_ADJUSTMENTS_v1_5.json` (30/30) |
| 4 | `IA-04` | product | Stale proposal | **PASS** | `evidence/HTTP_ACCEPTANCE_RESULTS.json`, `evidence/INDEPENDENT_PROBE_APPROVAL_STATUS_v1_6.json` (6/6) |
| 5 | `IA-05` | product | Authorization | **PASS** | `evidence/SECURITY_HARDENING_PROOF.json` (11/11), `evidence/INDEPENDENT_PRODUCT_CLOSURE_GATE_v1_0.json` |
| 6 | `IA-06` | product | Rollback and reopen | **PASS** | `evidence/HTTP_ACCEPTANCE_RESULTS.json`, `evidence/V083_CLI_LAUNCHER_DELIVERY.json` (9/9) |
| 7 | `IA-07` | product | Return settlement | **ISOLATED_SYNTHETIC_PASS_PROD_BLOCKED** | `evidence/EXPERIMENTAL_IA07_IA08_RESULTS.json` (2/2 PASS); ordinary `/v1/returns` remains fail-closed 422 |
| 8 | `IA-08` | product | Loss and partial continuation | **ISOLATED_SYNTHETIC_PASS_PROD_BLOCKED** | `evidence/EXPERIMENTAL_IA07_IA08_RESULTS.json` (2/2 PASS); ordinary partial continuation remains fail-closed |
| 9 | `IA-09` | product | Infeasible allocation | **PASS** | `evidence/HTTP_ACCEPTANCE_RESULTS.json` (10 PASS, 2 policy BLOCKED) |
| 10 | `IA-10` | product | Zero demand | **PASS** | `evidence/HTTP_ACCEPTANCE_RESULTS.json` |
| 11 | `IA-11` | product | Quarantine exclusion | **PASS** | `evidence/HTTP_ACCEPTANCE_RESULTS.json`, `evidence/INDEPENDENT_PRODUCT_CLOSURE_GATE_v1_0.json` |
| 12 | `IA-12` | product | Import provenance | **PASS** | `evidence/HTTP_ACCEPTANCE_RESULTS.json`, `evidence/V081_INTEGRATION_CLOSURE.json` (5/5) |
| 13 | `OA-G01` | product | Failed post-sowing regeneration | **PASS** | `evidence/OA_G01_G11_INDIVIDUAL_REPORT.json` (11/11) & `evidence/OA_V06_COMPLETION_VERIFICATION.json` (10/10) |
| 14 | `OA-G02` | product | Loan issue linkage | **PASS** | `evidence/OA_G01_G11_INDIVIDUAL_REPORT.json` (11/11) & `evidence/OA_V06_COMPLETION_VERIFICATION.json` (10/10) |
| 15 | `OA-G03` | product | Return linkage | **PASS** | `evidence/OA_G01_G11_INDIVIDUAL_REPORT.json` (11/11) & `evidence/OA_V06_COMPLETION_VERIFICATION.json` (10/10) |
| 16 | `OA-G04` | product | Sowing commitment transition | **PASS** | `evidence/OA_G01_G11_INDIVIDUAL_REPORT.json` (11/11) & `evidence/OA_V06_COMPLETION_VERIFICATION.json` (10/10) |
| 17 | `OA-G05` | product | Harvest linkage | **PASS** | `evidence/OA_G01_G11_INDIVIDUAL_REPORT.json` (11/11) & `evidence/SECURITY_HARDENING_PROOF.json` |
| 18 | `OA-G06` | product | Destructive quality sample | **PASS** | `evidence/OA_G01_G11_INDIVIDUAL_REPORT.json` (11/11) & `evidence/OA_V06_COMPLETION_VERIFICATION.json` (10/10) |
| 19 | `OA-G07` | product | Request fulfillment truth | **ISOLATED_SYNTHETIC_PASS_PROD_BLOCKED** | `evidence/OA_G01_G11_INDIVIDUAL_REPORT.json` (11/11) & `evidence/EXPERIMENTAL_IA07_IA08_RESULTS.json` (2/2) |
| 20 | `OA-G08` | product | Loan settlement truth | **PASS** | `evidence/OA_G01_G11_INDIVIDUAL_REPORT.json` (11/11) & `evidence/OA_V06_COMPLETION_VERIFICATION.json` (10/10) |
| 21 | `OA-G09` | product | Harvest deduplication | **PASS** | `evidence/OA_G01_G11_INDIVIDUAL_REPORT.json` (11/11) & `evidence/OA_V06_COMPLETION_VERIFICATION.json` (10/10) |
| 22 | `OA-G10` | product | Harvest completion truth | **PASS** | `evidence/OA_G01_G11_INDIVIDUAL_REPORT.json` (11/11) & `evidence/OA_V06_COMPLETION_VERIFICATION.json` (10/10) |
| 23 | `OA-G11` | product | Audit chain | **PASS** | `evidence/OA_G01_G11_INDIVIDUAL_REPORT.json` (11/11) & `evidence/INDEPENDENT_PRODUCT_CLOSURE_GATE_v1_0.json` |
| 24 | `IA-N01` | product | Integer grams | **PASS** | `evidence/V071_AUDIT_CLOSURE_RESULTS.json` (P04), `evidence/INDEPENDENT_PRODUCT_CLOSURE_GATE_v1_0.json` |
| 25 | `IA-N02` | product | Reversals | **PASS** | `evidence/INDEPENDENT_PROBE_ADJUSTMENTS_v1_5.json` (30/30), `evidence/INDEPENDENT_PROBE_RESTART_v1_5.json` (5/5); WS2 loss-only reversal policy kept OFF by default with nullable-season opt-in fix verified 12/12 in isolation (`proposals/VithaiGuard_Domain_Linked_Reversal_Policy_Proposal_v0.8.5/`); `DOMAIN_CORRECTION_SCOPE` remains `PENDING` |
| 26 | `IA-N03` | product | Mode isolation | **PASS** | `evidence/INDEPENDENT_PRODUCT_CLOSURE_GATE_v1_0.json` (54/54) |
| 27 | `IA-N04` | product | Capacity | **PASS** | `evidence/INDEPENDENT_PRODUCT_CLOSURE_GATE_v1_0.json` (54/54) |
| 28 | `IA-N05` | product | Dated eligibility | **PASS** | `evidence/V081_INTEGRATION_CLOSURE.json` (DATE-01/DATE-02), `evidence/INDEPENDENT_PRODUCT_CLOSURE_GATE_v1_0.json` |
| 29 | `IA-L01` | product | Protected read | **PASS** | `evidence/SECURITY_HARDENING_PROOF.json` (11/11), `evidence/INTEGRATED_APP_VERIFICATION.json` |
| 30 | `IA-L02` | product | Read-only snapshot | **PASS** | `evidence/INTEGRATED_APP_VERIFICATION.json`, `evidence/INDEPENDENT_PRODUCT_CLOSURE_GATE_v1_0.json` |
| 31 | `IA-L03` | product | Host and Origin | **PASS** | `evidence/SECURITY_HARDENING_PROOF.json` (11/11), `evidence/V071_AUDIT_CLOSURE_RESULTS.json` (P05) |
| 32 | `IA-L04` | product | Sample validation | **PASS** | `evidence/INTEGRATED_APP_VERIFICATION.json`, `evidence/INDEPENDENT_PRODUCT_CLOSURE_GATE_v1_0.json` |
| 33 | `IA-L05` | product | Loan immutability | **PASS** | `evidence/OA_G01_G11_INDIVIDUAL_REPORT.json` (11/11), `evidence/INTEGRATED_APP_VERIFICATION.json` |
| 34 | `C01` | product | API routes | **DECIDED_2026-12-07** (`D01/D13`, `docs/project-lead/DECISIONS.md`) | `SEMANTIC_DECISION_REGISTER.md` & `DECISION_REGISTER.md` |
| 35 | `C02` | product | Reserve policy | **DECIDED_2026-12-07** (`D03`, `docs/project-lead/DECISIONS.md`) | `SEMANTIC_DECISION_REGISTER.md` & `DECISION_REGISTER.md` |
| 36 | `C03` | product | Eligibility | **DECIDED_2026-12-07** (`D06`, `docs/project-lead/DECISIONS.md`) | `SEMANTIC_DECISION_REGISTER.md` & `DECISION_REGISTER.md` |
| 37 | `C04` | product | Local authentication | **DECIDED_2026-12-07** (`D07/D16`, `docs/project-lead/DECISIONS.md`) | `SEMANTIC_DECISION_REGISTER.md` & `DECISION_REGISTER.md` |
| 38 | `C05` | product | Quality-accepted repayment | **DECIDED_2026-12-07** (`D04`, `docs/project-lead/DECISIONS.md`) | `SEMANTIC_DECISION_REGISTER.md`; ordinary `/v1/returns` fail-closed 422; isolated proof in `tests/test_experimental_ia07_ia08.py` |
| 39 | `C06` | product | Approve-and-apply | **DECIDED_2026-12-07** (`D09/D12`, `docs/project-lead/DECISIONS.md`) | `SEMANTIC_DECISION_REGISTER.md` & `DECISION_REGISTER.md` |
| 40 | `C07` | product | Synthetic isolation | **DECIDED_2026-12-07** (`D14/D26`, `docs/project-lead/DECISIONS.md`) | `SEMANTIC_DECISION_REGISTER.md` & `DECISION_REGISTER.md` |
| 41 | `C08` | product | Explanations | **DECIDED_2026-12-07** (`D08/D11`, `docs/project-lead/DECISIONS.md`) | `SEMANTIC_DECISION_REGISTER.md` & `DECISION_REGISTER.md` |
| 42 | `C09` | product | Exact allocation | **DECIDED_2026-12-07** (`D10/D16`, `docs/project-lead/DECISIONS.md`) | `SEMANTIC_DECISION_REGISTER.md` & `DECISION_REGISTER.md` |
| 43 | `C10` | product | Versioned snapshot | **DECIDED_2026-12-07** (`D28/D29`, `docs/project-lead/DECISIONS.md`) | `SEMANTIC_DECISION_REGISTER.md` & `DECISION_REGISTER.md` |
| 44 | `MATH-01` | product | Engine lineage | **PASS** | `engine/bridge_v04/` (`56/56` manifest, `57/57` byte-identical files, `64/64` unittest) |
| 45 | `MATH-02` | product | M1 simulation | **PARTIAL_WILSON_PROPOSAL_PENDING_APPROVAL** | Pinned Astra `1.0.0-review` untouched (`60/75` Wilson boundary baseline; non-packet demo M1 `200` & default `422` in `evidence/V082_FRONTEND_DEMO_CLOSURE.json` & `evidence/V083_CLI_LAUNCHER_DELIVERY.json`); separately versioned `proposals/VithaiGuard_Astra_Wilson_Correction_Proposal_v1.0.1-proposed/` verified `75/75` Wilson + `18/18` actual original Astra `tests/run.py` (independent review) + isolated prototype checks pending Astra/Project Lead approval |
| 46 | `MATH-03` | product | M2 allocation | **PASS** | `engine/bridge_v04/` (`56/56` manifest, `64/64` unittest) & `evidence/HTTP_ACCEPTANCE_RESULTS.json` |
| 47 | `MATH-04` | product | M3 reserves | **PASS** | `engine/bridge_v04/` (`56/56` manifest, `64/64` unittest) & `evidence/V083_CLI_LAUNCHER_DELIVERY.json` (CLI-09) |
| 48 | `MATH-05` | product | M4 conservation | **PASS** | `engine/bridge_v04/` (`56/56` manifest, `64/64` unittest) & `evidence/V083_CLI_LAUNCHER_DELIVERY.json` (CLI-09) |
| 49 | `MATH-06` | product | Unsupported openings | **PASS** | `evidence/V082_FRONTEND_DEMO_CLOSURE.json`, `evidence/V083_CLI_LAUNCHER_DELIVERY.json` (CLI-01) |
| 50 | `MATH-07` | product | Worker boundary | **PASS** | `engine/bridge_v04/engine_boundary.py` unchanged; `evidence/V083_CLI_LAUNCHER_DELIVERY.json` (CLI-09); frozen-PyInstaller `sys.executable` risk documented in `docs/MACOS_PACKAGING_AND_UNINSTALL.md` |
| 51 | `API-01` | product | Contract completeness | **PASS** | `evidence/OPENAPI_CONTRACT_CLOSURE.json` (46/46 ops, 0 unmet, 0 missing explanation params) |
| 52 | `API-02` | product | Draft state binding | **PASS** | `evidence/INDEPENDENT_PRODUCT_CLOSURE_GATE_v1_0.json` (54/54) |
| 53 | `API-03` | product | Concurrent writes | **PASS** | `evidence/INDEPENDENT_PROBE_APPROVAL_STATUS_v1_6.json` (6/6 `RACE-01..06`, HTTP 409 `PROPOSAL_ALREADY_APPLIED`) |
| 54 | `API-04` | product | Unsupported workflows | **PASS** | `evidence/INDEPENDENT_PRODUCT_CLOSURE_GATE_v1_0.json` (54/54) |
| 55 | `SEC-01` | product | Loopback | **PASS** | `evidence/SECURITY_HARDENING_PROOF.json` (11/11), `evidence/V083_CLI_LAUNCHER_DELIVERY.json` (9/9) |
| 56 | `SEC-02` | product | Single-use launcher | **PASS** | `evidence/SECURITY_HARDENING_PROOF.json` (11/11), `evidence/V083_CLI_LAUNCHER_DELIVERY.json` (CLI-08) |
| 57 | `SEC-03` | product | Session and RBAC | **PASS** | `evidence/SECURITY_HARDENING_PROOF.json` (11/11), `evidence/V083_CLI_LAUNCHER_DELIVERY.json` (CLI-08) |
| 58 | `SEC-04` | product | CSRF | **PASS** | `evidence/SECURITY_HARDENING_PROOF.json` (11/11) |
| 59 | `SEC-05` | product | Input/output safety | **PASS** | `evidence/V071_AUDIT_CLOSURE_RESULTS.json` (P02/P03/P04), `evidence/INDEPENDENT_PRODUCT_CLOSURE_GATE_v1_0.json` |
| 60 | `IMP-01` | product | Eight templates | **PASS** | `evidence/OA_V06_COMPLETION_VERIFICATION.json`, `evidence/V081_INTEGRATION_CLOSURE.json` (IMP-08) |
| 61 | `IMP-02` | product | Exact normalization | **PASS** | `evidence/V081_INTEGRATION_CLOSURE.json` (IMP-08, DATE-01/DATE-02) |
| 62 | `IMP-03` | product | Import transaction | **PASS** | `evidence/V071_AUDIT_CLOSURE_RESULTS.json` (P01), `evidence/INDEPENDENT_PRODUCT_CLOSURE_GATE_v1_0.json` |
| 63 | `IMP-04` | product | Archive and export safety | **PASS** | `evidence/INTEGRATED_APP_VERIFICATION.json`, `evidence/V071_AUDIT_CLOSURE_RESULTS.json` (P03) |
| 64 | `DB-01` | product | Backup snapshot | **DECIDED_2026-12-07** (`D18`, `docs/project-lead/DECISIONS.md`) | Technical verification PASS (`evidence/V081_INTEGRATION_CLOSURE.json` REC-03, `evidence/ADVANCED_RECOVERY_RESULTS.json` 7/7); encryption/key policy pending Project Lead |
| 65 | `DB-02` | product | Actual restore | **DECIDED_2026-12-07** (`D19`, `docs/project-lead/DECISIONS.md`) | Technical verification PASS (`evidence/ADVANCED_RECOVERY_RESULTS.json` 7/7); production policy pending Project Lead |
| 66 | `DB-03` | product | Restore failures | **DECIDED_2026-12-07** (`D20`, `docs/project-lead/DECISIONS.md`) | Technical verification PASS (`evidence/ADVANCED_RECOVERY_RESULTS.json` 7/7); production policy pending Project Lead |
| 67 | `DB-04` | product | Migration | **DECIDED_2026-12-07** (`D21`, `docs/project-lead/DECISIONS.md`) | Technical verification PASS (`evidence/OA_V06_COMPLETION_VERIFICATION.json`); `0.2.2-candidate-oa-g01` adoption pending Project Lead |
| 68 | `DB-05` | product | Encryption | **DECIDED_2026-12-07** (`D17`, `docs/project-lead/DECISIONS.md`) | Unencrypted synthetic backups explicitly labeled; key management pending Project Lead (`SEMANTIC_DECISION_REGISTER.md`) |
| 69 | `UI-01` | product | React build | **BLOCKED_OFFLINE_SANDBOX_READY_FOR_HOST** | `evidence/FRONTEND_BUILD_STATUS.json`, `evidence/SANDBOX_FRONTEND_BUILD_BLOCKER.log`; `dist_react` vs `static_fallback` cleanly separated; zero fabricated lockfile or dist |
| 70 | `UI-02` | product | Five workspaces | **PASS** | `frontend/src/App.tsx`, `evidence/BROWSER_ACCEPTANCE_RESULTS.json` (10 PASS / 1 SKIP) |
| 71 | `UI-03` | product | Browser transaction | **BLOCKED_SANDBOX_POLICY_READY_FOR_HOST** | `frontend/e2e/playwright_acceptance.spec.ts` (16 independent compiled-React cases with committed-state & restart assertions + `scripts/owner_host_frontend_verify.sh`); `evidence/BROWSER_ACCEPTANCE_RESULTS.json` (10 live TCP PASS, 1 Chromium URLBlocklist SKIP) |
| 72 | `UI-04` | product | Localization | **PASS** | `localization/validate_translations.py` (244/244 EN/TA keys, 199/199 React literal keys, 15/15 Astra codes, 25/25 `[VERIFY]` flags preserved) |
| 73 | `UI-05` | product | Accessibility | **PASS** | `evidence/BROWSER_ACCEPTANCE_RESULTS.json` (ARIA landmarks & keyboard hooks verified; live screen-reader/Chromium check requires unblocked host) |
| 74 | `UI-06` | product | Numerical communication | **PASS** | `evidence/OPENAPI_CONTRACT_CLOSURE.json` (14/14 explanation params), `evidence/V081_INTEGRATION_CLOSURE.json` |
| 75 | `REL-01` | product | Clean reproducible build | **PARTIAL_BACKEND_VERIFIED_FRONTEND_HOST_REQUIRED** | Backend + CLI delivery 9/9 PASS (`evidence/V083_CLI_LAUNCHER_DELIVERY.json`); frontend `package-lock.json` & `dist_react` require internet-enabled host (`evidence/SANDBOX_FRONTEND_BUILD_BLOCKER.log`) |
| 76 | `REL-02` | product | Offline runtime | **PASS** | `evidence/OFFLINE_AUDIT.json` (36 files scanned, 0 external URLs), `evidence/V083_CLI_LAUNCHER_DELIVERY.json` (9/9) |
| 77 | `REL-03` | product | macOS Apple Silicon | **EXTERNAL_PLATFORM_VERIFICATION_REQUIRED** | `PLATFORM_MATRIX.md` & `docs/MACOS_PACKAGING_AND_UNINSTALL.md` (documents `sys.executable` frozen-PyInstaller worker-dispatch risk; recommends interpreter-based source delivery on arm64) |
| 78 | `REL-04` | product | Dependency and license | **PASS** | `THIRD_PARTY_LICENSES.md` (`openpyxl`, exact Noto Sans Tamil OFL paths, direct/transitive Python & npm inventory guidance) |
| 79 | `REL-05` | product | Performance | **PASS** | `evidence/PERFORMANCE_BENCHMARKS.json` (peak 1.3 MiB, startup 105.69 ms, M2 draft 104.46 ms, audit verify 10.53 ms) |
| 80 | `REL-06` | product | Acceptance review | **PASS** | All independent probes (`54/54` Closure, `30/30` Adjustments, `5/5` Restart, `6/6` Approval Race) and 14 maintained suites passing with honest remaining host/policy blockers |
| 81 | `P-FAIR` | product | Cumulative fairness | **DECIDED_2026-12-07** (`D09`, `docs/project-lead/DECISIONS.md`) | `SEMANTIC_DECISION_REGISTER.md`; fail-closed in production routes; isolated proof in `tests/test_experimental_ia07_ia08.py` |
| 82 | `P-TERMS` | product | Fractional repayment | **DECIDED_2026-12-07** (`D05`, `docs/project-lead/DECISIONS.md`) | `SEMANTIC_DECISION_REGISTER.md` |
| 83 | `P-WINDOW` | product | Planting window | **DECIDED_2026-12-07** (`D14`, `docs/project-lead/DECISIONS.md`) | `SEMANTIC_DECISION_REGISTER.md` |
| 84 | `P-KEY` | product | Backup key management | **DECIDED_2026-12-07** (`D17`, `docs/project-lead/DECISIONS.md`) | `SEMANTIC_DECISION_REGISTER.md` |
| 85 | `P-MIGRATION` | product | Failed-harvest schema adoption | **DECIDED_2026-12-07** (`D21`, `docs/project-lead/DECISIONS.md`) | `SEMANTIC_DECISION_REGISTER.md` |
| 86 | `P-FREEZE` | product | Master freeze | **DECIDED_2026-12-07** (`D30`, `docs/project-lead/DECISIONS.md`) | `SEMANTIC_DECISION_REGISTER.md` |
| 87 | `EXT-01` | product | Scientific holdout | **DECIDED_2026-12-07** (`D25`, `docs/project-lead/DECISIONS.md`) | Reserved holdout seeds `1000`–`1099` strictly untouched (`SEMANTIC_DECISION_REGISTER.md`) |
| 88 | `EXT-02` | product | Coordinator validation | **DECIDED_2026-12-07** (`D27`, `docs/project-lead/DECISIONS.md`) | `SEMANTIC_DECISION_REGISTER.md` (zero external outreach) |
| 89 | `EXT-03` | product | Competition eligibility | **DECIDED_2026-12-07** (`D02`, `docs/project-lead/DECISIONS.md`) | `SEMANTIC_DECISION_REGISTER.md` |
| 90 | `EXT-04` | product | Field data and claims | **DECIDED_2026-12-07** (`D26`, `docs/project-lead/DECISIONS.md`) | `SEMANTIC_DECISION_REGISTER.md` (isolated synthetic candidate only) |
| 91 | `EXT-05` | product | Release authorization | **DECIDED_2026-12-07** (`D31`, `docs/project-lead/DECISIONS.md`) | `SEMANTIC_DECISION_REGISTER.md` (Project Lead retains sole authority) |

## Summary Counts (91 Total)

- **PASS**: 57
- **PARTIAL_WILSON_PROPOSAL_PENDING_APPROVAL**: 1 (`MATH-02`)
- **PARTIAL_BACKEND_VERIFIED_FRONTEND_HOST_REQUIRED**: 1 (`REL-01`)
- **BLOCKED_OFFLINE_SANDBOX_READY_FOR_HOST**: 1 (`UI-01`)
- **BLOCKED_SANDBOX_POLICY_READY_FOR_HOST**: 1 (`UI-03`)
- **EXTERNAL_PLATFORM_VERIFICATION_REQUIRED**: 1 (`REL-03`)
- **ISOLATED_SYNTHETIC_PASS_PROD_BLOCKED**: 3 (`IA-07`, `IA-08`, `OA-G07`)
- **DECIDED_2026-12-07**: 26 (`C01–C10`, `DB-01–DB-05`, `P-FAIR`, `P-TERMS`, `P-WINDOW`, `P-KEY`, `P-MIGRATION`, `P-FREEZE`, `EXT-01–EXT-05`) — project lead accepted every recommendation in `docs/project-lead/DECISIONS.md`. Several decisions keep a feature off until a named condition is met (for example D04, D09, D16, D17, D21).
- **PENDING_PROJECT_LEAD_DECISION**: 0
