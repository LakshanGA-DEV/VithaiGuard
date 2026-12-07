# VithaiGuard

Offline-first, bilingual (Tamil/English) decision-support research prototype for community seed banks, developed for the RIDE 2027 project.

**Private development repository — synthetic data only. Release authorization is on HOLD.**

## Latest maintained application
v0.9.1, in [`app/`](app/): a test-harness hotfix on v0.9.0 (archive SHA-256 `adebf097b6fb6ccdf15be3117612d888bac6e2617320727240d27e80426e2f35`). Source manifest SHA-256 `6d716fc8916d836e9a774a8929c56fa466c2e7dbca9089a61f281f98aacf617d` (221 entries).

The project combines inventory and quality management, seed loans, multi-season shortage simulation, exact integer max-min allocation, reserve protection, and conservation/regeneration planning.

Stack: Python/FastAPI, SQLite, React/TypeScript/Vite, local mathematical reference engine and bilingual localization.

## Documentation
- [RELEASE_STATUS.md](RELEASE_STATUS.md): current evidence and blockers
- [docs/engineering/EXECUTION_CHECKLIST.md](docs/engineering/EXECUTION_CHECKLIST.md): engineering inventory, test matrix and next tasks
- [docs/engineering/SECURITY_REVIEW_v0.9.1.md](docs/engineering/SECURITY_REVIEW_v0.9.1.md): threat model and findings
- [docs/engineering/REFERENCE_MATERIAL_INVENTORY.md](docs/engineering/REFERENCE_MATERIAL_INVENTORY.md): supplied materials and conflicts
- [docs/application/RIDE_2027_APPLICATION_DOSSIER_DRAFT.md](docs/application/RIDE_2027_APPLICATION_DOSSIER_DRAFT.md): application draft (not submitted)
- [app/INSTALL_AND_VERIFY.md](app/INSTALL_AND_VERIFY.md): installation and test commands
- [ARTIFACTS.md](ARTIFACTS.md): checkpoint identities

## Repository import status
The v0.9.0 source was imported unchanged into `app/` and then updated to v0.9.1. Run its commands from that directory. Earlier checkpoint archives and external assurance archives have not been uploaded.

Do not publish publicly, activate unapproved policies, collect real farmer data, execute reserved scientific holdout seeds, or claim production readiness.
