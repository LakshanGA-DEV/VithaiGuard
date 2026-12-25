<div align="center">

# 🌾 VithaiGuard

**Offline, bilingual decision support for community seed banks.**
*விதைகார்ட் — சமூக விதை வங்கி*

![License: MIT](https://img.shields.io/badge/license-MIT-34d399)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-22d3ee)
![Node 20+](https://img.shields.io/badge/node-20%2B-22d3ee)
![Status: research prototype](https://img.shields.io/badge/status-research%20prototype-fbbf24)
![Works offline](https://img.shields.io/badge/internet-not%20required-a78bfa)

**[See it in action](#screenshots)**: screenshots of the app.

<img src="docs/screenshots/live_dashboard.png" alt="VithaiGuard dashboard, live" width="900" />

<sub>The running app, captured by the automated browser tests on synthetic demo data.</sub>

</div>

---

## Why this exists

Community seed banks keep traditional crop varieties alive by lending seed to farmers and collecting a share back after harvest. A coordinator has to keep many things in mind at the same time: how much seed is really in storage, which lots passed their germination test, who still owes seed, and how much must be held back so a variety is never lost.

These decisions matter most when there is not enough seed for everyone. VithaiGuard is a small tool that helps with exactly that moment. It keeps an exact ledger, shows where shortages are likely, and suggests a fair way to share scarce seed. The coordinator always makes the final call.

It is designed for the conditions a village seed bank actually has:

- **No internet.** Everything runs on one ordinary laptop, with no cloud account, no CDN and no tracking.
- **Tamil first.** Every screen works in Tamil and English, with the Noto Sans Tamil font bundled.
- **Exact numbers.** Seed is counted in whole grams, never rounded floating-point values.
- **A human decides.** The software proposes and explains; nothing is issued until a coordinator confirms.

## What it does

| Area | Features |
|---|---|
| 📦 Inventory and quality | Seed lots, receipts, germination tests with sample deduction, quarantine, loss and adjustment records |
| 🤝 Distribution and loans | Farmer requests, seed loans, returns, overdue tracking |
| 📈 Shortage outlook (M1) | Multi-season simulation with a Wilson confidence interval on germination rates |
| ⚖️ Fair allocation (M2) | Shares scarce seed by the **fraction of each request** that can be met. Simple cases use proportional shares with exact largest-remainder rounding to whole grams. With minimum amounts or packet sizes, an exact **max-min** method raises the worst-served request's fraction as high as possible first |
| 🛡️ Conservation reserve (M3) | Seed that is never offered for distribution, so a variety cannot be lent out of existence |
| 🌱 Regeneration (M4) | Shortlist of varieties that need to be grown out again soon |
| 📑 Reports and backup | CSV and XLSX import and export, typed SQLite backups with a verified restore, and a tamper-evident audit log |

Every allocation comes with a plain-language explanation of *why* each farmer received that amount.

## Screenshots

**From the running app** (captured after each passing browser test; all 24 are in [`docs/screenshots/app/`](docs/screenshots/app/)):

| Live dashboard (v0.9.3 interface) | Live fair allocation (two-thirds of every request met, reserve protected) |
|---|---|
| <img src="docs/screenshots/live_dashboard.png" width="420" alt="Live dashboard" /> | <img src="docs/screenshots/live_allocation.png" width="420" alt="Live allocation" /> |

**Design previews** (real stylesheet, synthetic sample values):

| Tamil interface | Approval dialog | Phone width |
|---|---|---|
| <img src="docs/screenshots/design_preview_dashboard_ta.png" width="300" alt="Tamil dashboard preview" /> | <img src="docs/screenshots/design_preview_approval_dialog.png" width="300" alt="Approval dialog preview" /> | <img src="docs/screenshots/design_preview_mobile.png" width="140" alt="Mobile preview" /> |

## Built to be trusted

- **Ledger integrity:** SQLite triggers reject impossible states, for example a loan that would issue more than the lot's eligible stock or dip into the conservation reserve. Every change is recorded in a SHA-256 hash-chained audit log that can be verified at any time.
- **Security:** loopback-only server, single-use launcher token, PBKDF2 credentials, CSRF protection, strict Content-Security-Policy, brute-force lockout, and parameterised SQL with a test that blocks string-built queries. See [SECURITY.md](SECURITY.md).
- **Synthetic data only:** the prototype ships with invented demo data, and a banner on every screen says so.
- **Honest status:** what has and has not been verified is tracked in [docs/release/RELEASE_STATUS.md](docs/release/RELEASE_STATUS.md).

## Quick start (macOS or Linux)

You need Python 3.11+ and Node.js 20+.

```bash
git clone https://github.com/LakshanGA-DEV/VithaiGuard.git
cd VithaiGuard/app

# 1. Backend environment, kept outside the repository
python3 -m venv ~/vg_venv
source ~/vg_venv/bin/activate
pip install -r backend/requirements-pydantic2.txt

# 2. Build the interface
(cd frontend && npm ci && npm run build)

# 3. Start the app with synthetic demo data
python3 launcher/start_local.py --demo-profile default --port 8765 --data-dir ~/vithaiguard_data
```

Open the address the launcher prints, paste the one-time launcher token within 5 minutes (restart the launcher if it expires), then set the coordinator and administrator credentials.

## Verifying it yourself

```bash
cd VithaiGuard/app && source ~/vg_venv/bin/activate
bash scripts/run_backend_tests.sh            # every Python suite, one PASS/FAIL line each
bash scripts/owner_host_frontend_verify.sh   # manifest, typecheck, unit tests, build, 24 browser tests
bash scripts/run_dependency_audit.sh         # npm audit and pip-audit (needs internet)
```

### Capturing real screenshots

```bash
VG_DEMO_SCREENSHOTS_DIR="$HOME/VithaiGuard/docs/screenshots/app" bash scripts/owner_host_frontend_verify.sh
```

A screenshot is saved after each browser test that **passes**, so every image shows a verified state of the running app.

## Project structure

```
VithaiGuard/
├── app/                      The application (everything runs from here)
│   ├── backend/              FastAPI service, ledger rules, security, backup and recovery
│   ├── engine/bridge_v04/    Mathematical engine (M1–M4) and its own test suite
│   ├── frontend/             React + TypeScript interface and a no-build fallback UI
│   ├── launcher/             One-command local start-up
│   ├── localization/         English and Tamil strings
│   ├── tests/                Python suites and the Playwright browser acceptance suite
│   └── scripts/              Verification, manifest and audit scripts
├── docs/
│   ├── PROJECT_EXPLAINED.md  The whole project in plain language
│   ├── application/          RIDE 2027 application dossier
│   ├── design/               UI design preview
│   ├── engineering/          Checklist, security review, reference inventory
│   ├── release/              Release status and artifact identities
│   └── screenshots/          Images used in this README
├── LICENSE                   MIT
└── SECURITY.md               Security controls and how to report issues
```

## Current status

**v0.9.3: research prototype with the redesigned "Vithai Intelligence" interface, fully verified on the owner's Mac (7 December 2026). Authorized by the project lead for a competition demo on synthetic data only (decision D31); not authorized for production or real farmer data.**

| Check | Result |
|---|---|
| Backend and engine suites | 18/18 pass |
| Browser acceptance (real Chrome, two demo profiles) | 24/24 pass |
| Security tests (headers, SQL injection, lockout) | Pass |
| Dependency audit (`pip-audit`, `npm audit`) | No known vulnerabilities |
| Source manifest before and after the run | 227/227 |

All 31 project-lead decisions are recorded in [docs/project-lead/DECISIONS.md](docs/project-lead/DECISIONS.md); the Wilson correction (D22) awaits a faculty review. Not done yet: field validation with a real seed bank and the Tamil review (25 flagged entries and 41 new labels). Details: [docs/release/RELEASE_STATUS.md](docs/release/RELEASE_STATUS.md).

## Roadmap

1. Review the Tamil agronomy terms with a native speaker who works in agriculture.
2. Pilot with one community seed bank using its own (consented) records, and change the tool based on what coordinators say.
3. Decide credential persistence and encrypted backups before any real data is stored.

## Documentation

- [docs/PROJECT_EXPLAINED.md](docs/PROJECT_EXPLAINED.md): the full explanation, from problem to maths to code
- [docs/project-lead/](docs/project-lead/): decision sheet, organiser email, Tamil review request, interview guide and demo script
- [docs/application/RIDE_2027_APPLICATION_DOSSIER_DRAFT.md](docs/application/RIDE_2027_APPLICATION_DOSSIER_DRAFT.md): RIDE 2027 application draft
- [docs/engineering/SECURITY_REVIEW.md](docs/engineering/SECURITY_REVIEW.md): threat model and findings
- [docs/engineering/EXECUTION_CHECKLIST.md](docs/engineering/EXECUTION_CHECKLIST.md): engineering checklist
- [app/INSTALL_AND_VERIFY.md](app/INSTALL_AND_VERIFY.md): detailed installation and test commands

## How it was built

VithaiGuard was designed and directed by Lakshan G A. AI coding assistants were used for parts of the implementation, testing and documentation. Every claim in this repository is meant to be checkable with the scripts above.

## License

[MIT](LICENSE). The bundled Noto Sans Tamil fonts use the SIL Open Font License 1.1. See [app/THIRD_PARTY_LICENSES.md](app/THIRD_PARTY_LICENSES.md).
