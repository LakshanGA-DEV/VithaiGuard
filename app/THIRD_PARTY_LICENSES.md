# Third-Party Software & Font License Notices (VithaiGuard v0.8.3)

## 1. Bundled Fonts
- **Noto Sans Tamil** (`frontend/public/fonts/NotoSansTamil-Regular.ttf`, `frontend/public/fonts/NotoSansTamil-Bold.ttf`, `frontend/static_fallback/fonts/NotoSansTamil-Regular.ttf`, `frontend/static_fallback/fonts/NotoSansTamil-Bold.ttf`)
  - Copyright: Google LLC
  - License: SIL Open Font License 1.1 (`licenses/OFL-1.1-Noto.txt`)

## 2. Backend Python Direct Dependencies (`backend/requirements-pydantic2.txt`)
- **FastAPI** — MIT License
- **Starlette** (transitive via FastAPI) — BSD-3-Clause License
- **Pydantic** (`pydantic` / `pydantic-core`) — MIT License
- **Uvicorn** (`uvicorn`, `h11`, `click`) — BSD-3-Clause License
- **PyYAML** — MIT License
- **jsonschema** — MIT License
- **openpyxl** (`et-xmlfile`) — MIT License (bilingual XLSX template import/export)
- **httpx** (`httpcore`, `anyio`, `sniffio`, `certifi`, `idna`) — BSD-3-Clause / MIT / MPL-2.0 Licenses (automated verification & testing)

*(Note: A complete transitive lock inventory must be generated via `pip freeze` / license audit in the target Python 3.11+ release environment before distribution.)*

## 3. Frontend Source Dependencies (`frontend/package.json`)
Installed via npm on an internet-enabled owner/build workstation (not bundled in the offline sandbox archive):
- **React & React DOM** (`react`, `react-dom`) — MIT License
- **TypeScript** (`typescript`, `@types/react`, `@types/react-dom`, `@types/node`) — Apache-2.0 / MIT Licenses
- **Vite & @vitejs/plugin-react** — MIT License
- **Vitest** — MIT License
- **@playwright/test** — Apache-2.0 License

*(Note: Full transitive npm license inventory must be exported from the resolved `frontend/package-lock.json` on the build host prior to distribution.)*

## 4. Upstream VithaiGuard Assets
- **Astra 6.2 Mathematical Engine (`1.0.0-review`) & Integration Bridge v0.4** — Included byte-identically (`57/57` files) in `engine/bridge_v04/` under the VithaiGuard RIDE 2027 project governance rules.
- **Separately Versioned Proposals (`proposals/`)** — Reviewable non-activated proposals (`VithaiGuard_Domain_Linked_Reversal_Policy_Proposal_v0.8.3` and `VithaiGuard_Astra_Wilson_Correction_Proposal_v1.0.1-proposed`) awaiting explicit Project Lead / Astra authority approval.

## Landing page fonts

Bricolage Grotesque, IBM Plex Mono and Noto Sans Tamil in `frontend/public/landing-fonts/` use the SIL Open Font License 1.1. The licence texts are in `frontend/public/landing-fonts/LICENSE.txt`.
