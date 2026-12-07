# Astra `1.0.1-review` Versioned Authority Adoption & Rollback Plan

- **Decision ID:** `WILSON_AUTHORITY` (`PENDING_PROJECT_LEAD_APPROVAL`)
- **Maintained `v0.8.5` Status:** **INACTIVE** — `engine/bridge_v04/` remains pinned to byte-identical `1.0.0-review` (`57/57` files).
- **Supplied Distribution:** `Astra_1.0.1-review.zip` (`SHA-256: 5e7cd731ee0022683b6e897bb83f6cd080d8b490c363c744482b37c4abbf446c`).

## Post-Approval Adoption Procedure
1. Obtain explicit scoped Project Lead sign-off referencing exact old (`780a8c30...`) and new (`5e7cd731...` / `4e545161...`) SHA-256 hashes.
2. Replace `engine/bridge_v04/upstream/astra/` from `Astra_1.0.1-review.zip` in a new versioned candidate (e.g., `v0.8.6`), update `engine/bridge_v04/SHA256SUMS.txt` and `backend/app.py` `engineVersion` -> `"astra-1.0.1-review"`.
3. Execute full verification on the adopted build: `18/18` original math tests (`tests/run.py`), `75/75` expanded Wilson numerical checks, `64/64` Bridge tests, M1–M4 golden parity & schema checks, live HTTP zero/interior/all-shortage controls, and full product/API regressions (`54/54`, `483/483`).
4. Preserve original `1.0.0-review` engine identity on all pre-adoption historical outputs.

## Rollback Procedure
Repin the complete original `1.0.0-review` archive (`57/57` Bridge files) and restore `engineVersion: "astra-1.0.0-review"` in a new build ID. Do not alter or delete historical records.

## Distribution-Level Adoption Requirement
- Upon explicit Project Lead approval of `WILSON_AUTHORITY`, adopt Astra's exact verified `Astra_1.0.1-review.zip` distribution (`SHA-256: 5e7cd731ee0022683b6e897bb83f6cd080d8b490c363c744482b37c4abbf446c`) via this formal adoption checklist rather than applying an isolated source-file overlay. Maintained `v0.8.7` retains pinned `1.0.0-review` (`5/6` HTTP interval controls vs `6/6` isolated proposed).
