# VithaiGuard after v0.9.4: current state (31 December 2026)

- **Added:** a printable sharing sheet and the Seed Care & Knowledge screen (storage check, seed for a difficult field, variety cards). Backend 21/21, unit 11/11, Playwright 28/28 on Linux. The engine, the ledger tables and the locked policies are unchanged; `variety_cards` is one new table made on the first save. **The macOS owner-host run is still to be done.** Competition demo on synthetic data only (D31).

---

# VithaiGuard v0.9.4 — Current State (26 December 2026)

- **v0.9.4** fixes the bugs found in a full audit, completes the workflow for new varieties and partly filled requests, and puts the interface in plain words. Backend 20/20, unit 11/11, Playwright 26/26 on Linux. The engine, schema and locked policies are unchanged. **The macOS owner-host run is still to be done.** Competition demo on synthetic data only (D31).

---

# VithaiGuard v0.9.3 — Current State (7 December 2026)

- **v0.9.3** redesigns the interface (sidebar shell and "Vithai Intelligence" dashboard on real data). **Owner Mac verdict PASS** on `bd7ce2d`: backend 18/18, Playwright 24/24, manifest 227/227. Follow-ups re-verified (PASS on `19ddfb8`). **Release decision (D31): authorized as a competition demo on synthetic data only.** D15 (300 s launcher token expiry) added afterwards; one more owner-host run needed.

---

# VithaiGuard v0.9.2 — Current State (7 December 2026)

- **Release verdict:** `HOLD`, for project-lead items only (26 policy decisions incl. S2/S5, Tamil agronomy review, field validation).
- **Verified on the owner Mac:** owner-host verdict PASS — backend 18/18, Playwright 24/24 across both demo profiles, typecheck, Vitest 8/8, build, live asset check, manifest 226/226; pip-audit and npm audit clean after the dependency upgrade.

---

# VithaiGuard v0.9.1 — Current State (7 December 2026)

- **Release verdict:** `HOLD` — unchanged from v0.9.0. v0.9.1 only repairs the owner-host test harness and adds engine property checks; see `CHANGELOG.md`.
- **Verified in the Linux review environment (7 Dec 2026):** source manifest; Bridge manifest 56/56; Bridge unit tests 64/64; owner-host pipeline tests 7/7; localisation validation (25 `[VERIFY]` flags); engine property checks 4/4; Playwright discovery 12/12 per profile.
- **Not verified there:** the 14 backend/HTTP suites need FastAPI, which could not be installed; Vitest, Vite build and browser execution need npm packages and Chromium.
- **Next required run:** `bash scripts/owner_host_frontend_verify.sh` on the owner Mac.

---

# VithaiGuard v0.9.0 — Project State & Readiness Verdict

- **Release Verdict:** `HOLD_PENDING_OWNER_HOST_BUILD_BROWSER_AND_PROJECT_LEAD_APPROVAL` (`FUNCTIONAL_CANDIDATE_WITH_EXPLICIT_PLATFORM_OR_POLICY_BLOCKERS`)
- **Authorization Mode:** `SYNTHETIC_ISOLATED` only (zero real farmer data, zero unapproved policy activation, zero unapproved engine replacement, zero production deployment).
- **Maintained Lineage:**
  1. `VithaiGuard_Neon_Final_Integration_v0.8.1.zip` (`SHA-256: 183991e6aecd2c80d1bed264acd59ce3b4c9d5a798e614fd7713110641926330`, 151/151 manifest)
  2. `VithaiGuard_Neon_Final_Frontend_Demo_v0.8.2.zip` (`SHA-256: 6ecc372a374312e1f450dfdaebb90a0d69492c9c32cb88be401fc06ca4241dbd`, 152/152 manifest)
  3. `VithaiGuard_Neon_Final_Release_Candidate_v0.8.3.zip` (`SHA-256: 20e961124afb7aedef4e7e16b471faa70cdfb71f32f7654970a519b574813575`, 170/170 manifest)
  4. `VithaiGuard_Neon_Final_Frontend_Authority_Closure_v0.8.4.zip` (`SHA-256: 65ba43ffab9312565f81f3c8e5a9a82a5a26ff970541391a1083e05d73570efa`, 173/173 manifest)
  5. `VithaiGuard_Neon_Final_Execution_v0.8.5.zip` (`SHA-256: 464fc8590fad1f44858f36e04147ef640f59a1712573bf74c383ff951dc679e5`, 187/187 manifest)
  6. `VithaiGuard_Neon_Final_Host_Closure_v0.8.6.zip` (`SHA-256: b91eb7c4421e2bd61b103acc9adf33f57006c1e88b419fb1f46f0dadbb0305e0`)
  7. `VithaiGuard_Neon_Final_Blocker_Closure_v0.8.7.zip` (`SHA-256: dfa7567c5ce22fa40ed0225d8f4b900ffde28b262650c021e7d23b3ab1122f03`, 209/209 manifest)
  8. `VithaiGuard_Neon_Final_Execution_Closure_v0.8.8.zip` (`SHA-256: eb4e71f058f2e1f5d06915933db8cb9a6aa0d191705365b90d09fd89872def71`, 212/212 manifest)
  9. `VithaiGuard_Neon_Three_Gap_Integration_Closure_v0.8.9.zip` (`SHA-256: d93a154145724df4154ab60867330afbf3939aeac279d91d793c9aa1eef4c67f`, 213/213 manifest)
  10. `VithaiGuard_Neon_Final_Convergence_v0.9.0.zip` (Current candidate — portable macOS/Linux owner-host pipeline, 8-file sanitized exporter, version-reconciled lockfile, lifecycle recovery boundary verification, and reconciled governance register)

## v0.9.0 Verified Results (Merged Maintained Candidate)
- **Pinned Bridge v0.4 & Astra `1.0.0-review`:** `56/56` manifest PASS, `57/57` files byte-identical, `64/64` unit tests PASS.
- **Supplied Three-Gap Proposal Controls (Executed Directly on Merged Candidate):**
  - `Product Closure Gate`: **54/54 PASS** (`0 FAIL, 0 BLOCKED`)
  - Original storage controls (`probe_storage.cjs`, standalone utility): **6/6 PASS** (`STORAGE-01..06`)
  - Expanded storage controls (`extra_storage.cjs`, standalone utility): **8/8 PASS** (`EXT-01..08`)
  - Additional state-machine controls (`strict_storage.cjs`, standalone utility): **12/12 PASS** (`STATE-01..12`)
  - M1 mathematical & C05 provenance controls (`tests/verify_m1_c05_provenance.py`): **15/15 PASS** (`3/3` M1 + `12/12` C05)
  - Execution controls (`tests/verify_v088_execution_controls.py`): **ALL PASS** (`C05_PROVENANCE: 12/12`)
  - Adjustment response controls (`probe_adjustment_outcome.py`): **5/5 PASS**
  - Session & TTL controls (`probe_session_ttl.py`): **18/19 PASS** (`TTL-04` expected unactivated default `launcher_token_ttl_seconds=None`)
  - Managed launcher live probes (`probe_live.mjs`): **2/2 profiles PASS** (`default`, `m1-nonpacket-demo`)
- **Maintained Regression & Delivery Suites:**
  - `tests/test_v083_launcher_and_delivery.py`: **9/9 PASS**
  - `tests/test_openapi_contract_closure.py`: **46/46 PASS** (`0` unmet checks, `0` missing explanation params)
  - `tests/test_v082_frontend_demo_closure.py`: **4/4 PASS** (`244` EN/TA keys, `199/199` React literal keys, `25/25` `[VERIFY]` flags preserved)
  - `tests/run_http_acceptance.py`: **10 PASS, 0 FAIL, 2 POLICY BLOCKED** (`IA-07`, `IA-08`)
- **Staged Non-Activated Proposals (`proposals/`):**
  - `VithaiGuard_Astra_1.0.1-review_Adoption_Proposal/`: Exact supplied `Astra_1.0.1-review.zip` (`SHA-256: 5e7cd731ee0022683b6e897bb83f6cd080d8b490c363c744482b37c4abbf446c`) staged (`WILSON_AUTHORITY` remains `PENDING`; pinned `1.0.0-review` untouched).
  - `VithaiGuard_Domain_Linked_Reversal_Policy_Proposal_v0.8.5/`: **12/12 PASS** in isolation (`enforce_loss_only_reversals=False` by default; `DOMAIN_CORRECTION_SCOPE` remains `PENDING`).
  - `VithaiGuard_SEC02_Launcher_Token_TTL_Proposal_v0.8.7/`: `launcher_token_ttl_seconds=None` by default (unactivated pending approval).

## Canonical Owner-Host Verification Command
On an internet-enabled, unblocked host (Apple Silicon macOS or Linux/Windows) with **Node.js >= 20 LTS** and **Python >= 3.11**:
```bash
bash scripts/owner_host_frontend_verify.sh
```
Outputs: `evidence/owner_host/HOST_ENVIRONMENT_PRE.json`, `DIST_REACT_ASSET_HASHES.json`, per-profile Playwright JSON reports (`default`, `m1-nonpacket-demo`), raw logs, and sanitized evidence export.

## Explicit Remaining Blockers & Boundaries (Not Claimed Resolved)
1. **Offline Sandbox Node 18 & Network Blocker (`UI-01`, `REL-01`):** Sandbox runs Node `v18.20.4` with outbound internet disabled. Neither `node_modules` nor `frontend/dist_react/` was fabricated; standalone utility/TypeScript checks are NOT full React compilation or browser acceptance.
2. **Real Compiled-React Browser Execution (`UI-03`):** Sandbox Chromium enforces enterprise `URLBlocklist` on `127.0.0.1`, `localhost`, and `file://`. Run `bash scripts/owner_host_frontend_verify.sh` on an unblocked owner host.
3. **`sessionStorage` Durability Boundary:** `sessionStorage` does not establish cross-browser durability; browser closure, multiple tabs, changed origins/ports, and restoration boundaries remain explicit review items for owner-host browser verification.
4. **Target Hardware Delivery (`REL-03`) & Governance Approvals:** Native Apple Silicon macOS / Windows verification, all 26 Neon `PENDING_PROJECT_LEAD_DECISION` items + 6 Astra `governance/approval-delta.json` proposals, 25 Tamil agronomist `[VERIFY]` terms, reserved holdout seeds `1000`–`1099`, and independent final QA acceptance remain pending.
