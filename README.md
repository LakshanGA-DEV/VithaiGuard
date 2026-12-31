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

<img src="docs/screenshots/dashboard.png" alt="VithaiGuard dashboard" width="900" />

<sub>The running app on made-up demo data.</sub>

</div>

---

## Landing page

Open `/static/landing.html` in the running app. Everything on it moves and can be tried out.

![VithaiGuard landing page](docs/screenshots/landing-page.webp)

<details>
<summary>On a phone</summary>

<img src="docs/screenshots/landing-page-phone.webp" alt="VithaiGuard landing page on a phone" width="300">

</details>

## Why this exists

Community seed banks keep traditional crop varieties alive by lending seed to farmers and collecting a share back after harvest. A coordinator has to keep many things in mind at the same time: how much seed is really in storage, which lots passed their germination test, who still owes seed, and how much must be held back so a variety is never lost.

These decisions matter most when there is not enough seed for everyone. VithaiGuard is a small tool that helps with exactly that moment. It keeps an exact ledger, shows where shortages are likely, and suggests a fair way to share scarce seed. The coordinator always makes the final call.

Three more problems sit beside this one. Stored seed can die without anyone noticing. A farmer with a salty or flooded field may not know which old variety can stand it. And what an older farmer knows about a variety is lost if nobody writes it down. The Seed Care & Knowledge screen is for these.

It is designed for the conditions a village seed bank actually has:

- **No internet.** Everything runs on one ordinary laptop, with no cloud account, no CDN and no tracking.
- **Tamil first.** Every screen works in Tamil and English, with the Noto Sans Tamil font bundled.
- **Exact numbers.** Seed is counted in whole grams, never rounded floating-point values.
- **A human decides.** The software proposes and explains; nothing is issued until a coordinator confirms.

## What it does

| Area | Features |
|---|---|
| 📦 Inventory and quality | Seed lots, receipts, germination tests with sample deduction, automatic hold of failed lots, losses and corrections |
| 🤝 Distribution and loans | Farmer requests by anonymous code, fair sharing, seed loans with due dates. Recording returned seed is built but locked until the repayment rule is approved |
| 📈 Shortage outlook (M1) | Plays out many possible seasons from your own assumptions and reports the chance of running short, with a 95% range |
| ⚖️ Fair allocation (M2) | Shares scarce seed by the **fraction of each request** that can be met. Simple cases use proportional shares with exact largest-remainder rounding to whole grams. With minimum amounts or packet sizes, an exact **max-min** method raises the worst-served request's fraction as high as possible first |
| 🛡️ Conservation reserve (M3) | Seed that is never offered for distribution, so a variety cannot be lent out of existence |
| 🌱 Regeneration (M4) | Shortlist of varieties that need to be grown out again soon |
| 🌡️ Storage check | Says which stored lots are losing their life: old tests, a real fall in germination, or paddy too damp to keep |
| 🧭 Seed for a difficult field | Finds the varieties recorded as standing up to flood, drought, salt or pests, with the source and the amount that can be shared |
| 📖 Variety cards | Saves what farmers know about a variety, keeps every version, and exports only what they agreed to share |
| 📑 Reports and backup | CSV and Excel import with a check before saving, CSV export, verified backup and restore, and a tamper-evident history |

Every allocation comes with a plain-language explanation of *why* each farmer received that amount.

## Screenshots

All pictures are from the running app on made-up demo data.

| Fair sharing: two-thirds of every request met, reserve protected | Forecast from assumptions you can change |
|---|---|
| <img src="docs/screenshots/fair_share.png" width="420" alt="Fair sharing screen" /> | <img src="docs/screenshots/forecast.png" width="420" alt="Planning and forecast screen" /> |

| Seed care: which lots need attention, and seed for a salty field |
|---|
| <img src="docs/screenshots/seed_care.png" width="840" alt="Seed Care and Knowledge screen" /> |

| Tamil interface | Stock and germination tests | On a phone-sized screen |
|---|---|---|
| <img src="docs/screenshots/dashboard_tamil.png" width="300" alt="Dashboard in Tamil" /> | <img src="docs/screenshots/inventory.png" width="300" alt="Inventory screen" /> | <img src="docs/screenshots/phone_dashboard.png" width="150" alt="Dashboard at phone width" /> |

## Built to be trusted

- **Ledger integrity:** SQLite triggers reject impossible states, for example a loan that would issue more than the lot's eligible stock or dip into the conservation reserve. Every change is recorded in a SHA-256 hash-chained audit log that can be verified at any time.
- **Security:** loopback-only server, single-use launcher token, PBKDF2 credentials, CSRF protection, strict Content-Security-Policy, brute-force lockout, and parameterised SQL with a test that blocks string-built queries. See [SECURITY.md](SECURITY.md).
- **Synthetic data only:** the prototype ships with invented demo data, and a banner on every screen says so.
- **Honest status:** what has and has not been verified is tracked in [docs/release/RELEASE_STATUS.md](docs/release/RELEASE_STATUS.md).

## Quick start

You need Python 3.11+ and Node.js 20+. Internet is needed only for the first start.

```bash
git clone https://github.com/LakshanGA-DEV/VithaiGuard.git
cd VithaiGuard
python3 start.py
```

On Windows, use `py start.py` in the last step. (Tested on Linux; earlier versions were also verified on macOS. Windows has not been tested yet.)

The browser opens already signed in to view. Choose a coordinator PIN and an administrator passphrase, unlock a role, and follow the "What to do next" list. Your data and the Python packages stay in `~/.vithaiguard`; delete that folder to start fresh.

`python3 start.py --profile default` shows a bank that gives seed only in whole 1 kg packets. Manual steps are in [app/INSTALL_AND_VERIFY.md](app/INSTALL_AND_VERIFY.md).

## Verifying it yourself

```bash
cd VithaiGuard/app
python3 -m venv ~/vg_venv && source ~/vg_venv/bin/activate
pip install -r backend/requirements-pydantic2.txt
bash scripts/run_backend_tests.sh            # every Python suite, one PASS/FAIL line each
bash scripts/owner_host_frontend_verify.sh   # manifest, typecheck, unit tests, build, browser tests
bash scripts/run_dependency_audit.sh         # npm audit and pip-audit (needs internet)
```

## Project structure

```
VithaiGuard/
├── start.py                  One command to start the app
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
│   ├── engineering/          Checklist, security review, Tamil review lists
│   ├── project-lead/         Recorded project decisions
│   ├── release/              Release status and artifact identities
│   └── screenshots/          Images used in this README
├── LICENSE                   MIT
└── SECURITY.md               Security controls and how to report issues
```

## Current status

**v0.9.4: research prototype for a competition demo on synthetic data only. Not authorized for production or real farmer data.**

| Check (31 December 2026, Linux) | Result |
|---|---|
| Backend and engine suites | 21/21 pass |
| Unit tests of the interface | 11/11 pass |
| Browser tests (Chrome, two demo profiles) | 28/28 pass |
| Dependency audit (`pip-audit`, `npm audit`, 31 December 2026) | No known vulnerabilities |

v0.9.3 passed the full verification on macOS on 7 December 2026; v0.9.4 still has to be rerun there. What changed is in [app/CHANGELOG.md](app/CHANGELOG.md).

**Limits to know about:** no field test with a real seed bank yet; the Tamil text needs a review by a native speaker who knows agriculture (the lists are in `docs/engineering/`); the 95% range of the forecast can be slightly off at the extremes, and its correction awaits a faculty review (D22); one computer only; the demo runs on a fixed date (3 December 2026) so results can be repeated. Project decisions are recorded in [docs/project-lead/DECISIONS.md](docs/project-lead/DECISIONS.md).

## Roadmap

1. Review the Tamil agronomy terms with a native speaker who works in agriculture.
2. Pilot with one community seed bank using its own (consented) records, and change the tool based on what coordinators say.
3. Decide credential persistence and encrypted backups before any real data is stored.

## Documentation

- [docs/VithaiGuard_project_summary.pdf](docs/VithaiGuard_project_summary.pdf): five-page summary: need, idea, technology and limits
- [docs/PROJECT_EXPLAINED.md](docs/PROJECT_EXPLAINED.md): the full explanation, from problem to maths to code
- [docs/project-lead/DECISIONS.md](docs/project-lead/DECISIONS.md): recorded project decisions
- [docs/engineering/SECURITY_REVIEW.md](docs/engineering/SECURITY_REVIEW.md): threat model and findings
- [docs/engineering/EXECUTION_CHECKLIST.md](docs/engineering/EXECUTION_CHECKLIST.md): engineering checklist
- [app/INSTALL_AND_VERIFY.md](app/INSTALL_AND_VERIFY.md): detailed installation and test commands

## License

[MIT](LICENSE). The bundled Noto Sans Tamil fonts use the SIL Open Font License 1.1. See [app/THIRD_PARTY_LICENSES.md](app/THIRD_PARTY_LICENSES.md).
