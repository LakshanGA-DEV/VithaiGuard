# VithaiGuard v0.7.0 — Coordinator User Workflow Guide

## 1. Session Bootstrap & Role Unlock
1. Open the localhost URL printed by the launcher.
2. Paste the single-use `launcherToken` and click **Exchange Token** (establishes `viewer` session + HttpOnly cookie + CSRF token).
3. Enter the Coordinator PIN and click **Unlock Role** to enable operational writes.

## 2. Five Workspaces
- **Dashboard:** KPI cards, inventory vs. eligible unreserved stock chart (integer grams), viability proxy disclaimer.
- **Inventory & Quality:** Search/filter seed lots, record receipts, run germination tests (atomic destructive sample debit; invalid sample counts rejected `422`).
- **Distribution & Loans:** Review farmer requests, inspect active loans (immutable contractual obligations). Ordinary `/v1/returns` remains fail-closed pending C05 policy sign-off.
- **Planning & Conservation:** Run live Astra M2 Max-Min allocation drafts and atomic approvals (stale snapshot protected `409`), M1 reserve previews, M3 simulation previews, and M4 conservation priority rankings. Unapproved C05/B-PART production buttons are visibly disabled.
- **Reports & System:** Export formula-safe CSV/XLSX templates, verify SHA-256 audit hash chain, inspect settings, and run administrator backups/restores.

## 3. Bilingual Interface (English / தமிழ்)
Click **தமிழ் / English** in the top bar to switch all 64 UI keys and 15 Astra warning/status codes offline. Twenty-five agricultural terms marked `[VERIFY]` await Tamil agronomist sign-off.
