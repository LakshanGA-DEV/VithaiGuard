import React, { useState } from "react";
import { vithaiApi } from "../api/client";
import type { AuditVerifyResult, ImportPreviewResponse, UserRole } from "../types/api";

export interface BackupIdentityState {
  backupPath: string;
  expectedSha256: string;
  expectedLogicalHash: string;
}

interface Props {
  role: UserRole;
  csrfToken: string;
  t: (k: string, fb?: string) => string;
  onRefresh: () => Promise<void>;
  onNotify: (msg: string, isError?: boolean) => void;
  backupIdentity?: BackupIdentityState;
  onBackupIdentityChange?: (next: BackupIdentityState) => void;
}

export const ReportsSystemWorkspace: React.FC<Props> = ({ role, csrfToken, t, onRefresh, onNotify, backupIdentity, onBackupIdentityChange }) => {
  const [templateId, setTemplateId] = useState("TPL-06");
  const [csvText, setCsvText] = useState("");
  const [xlsxBase64, setXlsxBase64] = useState("");
  const [uploadedFileName, setUploadedFileName] = useState("");
  const [preview, setPreview] = useState<ImportPreviewResponse | null>(null);
  const [commitRes, setCommitRes] = useState<Record<string, unknown> | null>(null);
  const [restoreRes, setRestoreRes] = useState<Record<string, unknown> | null>(null);
  const [audit, setAudit] = useState<AuditVerifyResult | null>(null);
  const [settings, setSettings] = useState<Record<string, unknown> | null>(null);
  const [backupRes, setBackupRes] = useState<Record<string, unknown> | null>(null);
  const [verifyRes, setVerifyRes] = useState<Record<string, unknown> | null>(null);
  const [localBackupId, setLocalBackupId] = useState<BackupIdentityState>({
    backupPath: "",
    expectedSha256: "",
    expectedLogicalHash: "",
  });
  const activeBackupId = backupIdentity ?? localBackupId;
  const setBackupField = (patch: Partial<BackupIdentityState>) => {
    const next = { ...activeBackupId, ...patch };
    if (onBackupIdentityChange) onBackupIdentityChange(next);
    else setLocalBackupId(next);
  };
  const restorePath = activeBackupId.backupPath;
  const restoreSha256 = activeBackupId.expectedSha256;
  const restoreLogicalHash = activeBackupId.expectedLogicalHash;
  const setRestorePath = (v: string) => setBackupField({ backupPath: v });
  const setRestoreSha256 = (v: string) => setBackupField({ expectedSha256: v });
  const setRestoreLogicalHash = (v: string) => setBackupField({ expectedLogicalHash: v });

  const canWrite = role === "coordinator" || role === "administrator";
  const isAdmin = role === "administrator";

  function handleFileUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploadedFileName(file.name);
    const reader = new FileReader();
    if (file.name.toLowerCase().endsWith(".xlsx")) {
      reader.onload = () => {
        const res = String(reader.result ?? "");
        const b64 = res.includes(",") ? res.split(",")[1] : res;
        setXlsxBase64(b64);
        setCsvText("");
        onNotify(t("reports.xlsx_loaded", `Loaded XLSX workbook (${file.name}) for preview.`));
      };
      reader.readAsDataURL(file);
    } else {
      reader.onload = () => {
        setCsvText(String(reader.result ?? ""));
        setXlsxBase64("");
        onNotify(t("reports.csv_loaded", `Loaded CSV file (${file.name}) for preview.`));
      };
      reader.readAsText(file, "utf-8");
    }
  }

  async function handlePreview() {
    try {
      const payload = xlsxBase64
        ? { xlsxBase64, templateId }
        : { csvText, templateId };
      const res = await vithaiApi.previewImport(csrfToken, payload);
      setPreview(res);
      onNotify(
        t("reports.preview_done", `Import preview completed (${res.valid ? "VALID" : "HAS ERRORS"}, canCommit=${String(res.canCommit)}).`),
        !res.valid
      );
    } catch (err) {
      onNotify(err instanceof Error ? err.message : t("reports.preview_failed", "Preview failed"), true);
    }
  }

  async function handleCommit() {
    if (!preview) return;
    try {
      const payload = xlsxBase64
        ? {
            xlsxBase64,
            templateId,
            expectedPreviewDigest: preview.previewDigest,
            expectedRevision: preview.baseRevision,
          }
        : {
            csvText,
            templateId,
            expectedPreviewDigest: preview.previewDigest,
            expectedRevision: preview.baseRevision,
          };
      const res = await vithaiApi.commitImport(csrfToken, payload);
      setCommitRes(res);
      await onRefresh();
      onNotify(t("reports.commit_done", `Import committed: ${JSON.stringify(res)}`));
    } catch (err) {
      onNotify(err instanceof Error ? err.message : t("reports.commit_failed", "Commit failed"), true);
    }
  }

  async function handleVerifyAudit() {
    try {
      const res = await vithaiApi.verifyAudit();
      setAudit(res);
      onNotify(
        t("reports.audit_done", `Audit chain verified: valid=${String(res.auditChain.valid)}, ledgerConsistent=${String(res.consistent)}.`),
        !res.consistent
      );
    } catch (err) {
      onNotify(err instanceof Error ? err.message : t("reports.audit_failed", "Audit verification failed"), true);
    }
  }

  async function handleBackup() {
    try {
      const res = await vithaiApi.createBackup(csrfToken);
      setBackupRes(res);
      const ls = res.logicalState as Record<string, unknown> | undefined;
      setBackupField({
        backupPath: typeof res.backupPath === "string" ? res.backupPath : restorePath,
        expectedSha256: typeof res.sha256 === "string" ? res.sha256 : restoreSha256,
        expectedLogicalHash: ls && typeof ls.logicalStateHash === "string" ? ls.logicalStateHash : restoreLogicalHash,
      });
      onNotify(t("reports.backup_done", "Verified SQLite backup created with collision-resistant filename & full logical fingerprint."));
    } catch (err) {
      onNotify(err instanceof Error ? err.message : t("reports.backup_failed", "Backup failed"), true);
    }
  }

  async function handleVerifyBackup() {
    try {
      const res = await vithaiApi.verifyBackup(csrfToken, {
        backupPath: restorePath.trim(),
        expectedSha256: restoreSha256.trim(),
        expectedLogicalHash: restoreLogicalHash.trim() || undefined,
      });
      setVerifyRes(res);
      onNotify(t("reports.verify_backup_done", "Staged backup verification passed."));
    } catch (err) {
      onNotify(err instanceof Error ? err.message : t("reports.verify_backup_failed", "Staged backup verification failed"), true);
    }
  }

  async function handleRestoreBackup() {
    try {
      const res = await vithaiApi.restoreBackup(csrfToken, {
        backupPath: restorePath.trim(),
        expectedSha256: restoreSha256.trim(),
        expectedLogicalHash: restoreLogicalHash.trim() || undefined,
        confirmOverwriteLiveDb: true,
      });
      setRestoreRes(res);
      await onRefresh();
      onNotify(t("reports.restore_done", "Guarded atomic backup restore completed."));
    } catch (err) {
      onNotify(err instanceof Error ? err.message : t("reports.restore_failed", "Backup restore failed"), true);
    }
  }

  return (
    <section id="tab-reports" role="tabpanel" aria-label={t("nav.reports", "Reports & System")}>
      <div className="card">
        <h2>{t("reports.import_title", "Bilingual Data Import (CSV / XLSX, TPL-01 through TPL-08)")}</h2>
        <div className="toolbar">
          <select id="sel-import-template" value={templateId} onChange={(e) => setTemplateId(e.target.value)} aria-label={t("reports.template_aria", "Import Template")} style={{ maxWidth: 260 }}>
            <option value="TPL-01">TPL-01: Inventory Receipts (Committable)</option>
            <option value="TPL-02">TPL-02: Historical Loans (Preview Only)</option>
            <option value="TPL-03">TPL-03: Returns (Policy Blocked C05)</option>
            <option value="TPL-04">TPL-04: Quality Tests (Committable)</option>
            <option value="TPL-05">TPL-05: Demand Requests (Committable)</option>
            <option value="TPL-06">TPL-06: Physical Loss Adjustments (Committable)</option>
            <option value="TPL-07">TPL-07: Regeneration (Review Only)</option>
            <option value="TPL-08">TPL-08: Historical Summary (Reconciliation Only)</option>
          </select>
          <input
            id="inp-import-file"
            type="file"
            accept=".xlsx,.csv,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            onChange={handleFileUpload}
            aria-label={t("reports.upload_file", "Upload CSV or XLSX File")}
          />
          <button id="btn-import-preview" className="btn" type="button" onClick={handlePreview} disabled={!canWrite || (!csvText.trim() && !xlsxBase64)}>
            {t("action.preview_import", "Preview Import")}
          </button>
          <button id="btn-import-commit" className="btn btn-secondary" type="button" onClick={handleCommit} disabled={!canWrite || !preview?.canCommit}>
            {t("action.commit_import", "Commit Validated Batch")}
          </button>
        </div>
        {uploadedFileName && <p className="kpi-label">{t("reports.loaded_file", "Loaded file")}: {uploadedFileName}</p>}
        <textarea
          id="txt-import-csv"
          rows={4}
          value={csvText}
          onChange={(e) => {
            setCsvText(e.target.value);
            if (e.target.value) setXlsxBase64("");
          }}
          placeholder={t("reports.csv_placeholder", "Paste CSV content with English or Tamil headers, or upload an .xlsx/.csv file above...")}
          aria-label={t("reports.csv_aria", "CSV Import Text")}
        />
        {preview && <pre id="import-preview-result" style={{ overflowX: "auto", fontSize: "0.82rem" }}>{JSON.stringify(preview, null, 2)}</pre>}
        {commitRes && <pre id="import-commit-result" style={{ overflowX: "auto", fontSize: "0.82rem" }}>{JSON.stringify(commitRes, null, 2)}</pre>}
      </div>

      <div className="card">
        <h2>{t("reports.system_title", "Exports, Audit Integrity, Settings & Verified Backup / Restore")}</h2>
        <div className="toolbar">
          <a id="btn-export-csv" className="btn" href="/v1/exports/inventory.csv">{t("action.export_csv", "Export Inventory CSV")}</a>
          <button className="btn btn-secondary" type="button" onClick={handleVerifyAudit} disabled={role === "unauthenticated"}>
            {t("action.verify_audit", "Verify Audit & Ledger")}
          </button>
          <button className="btn btn-secondary" type="button" onClick={async () => setSettings(await vithaiApi.getSettings())} disabled={role === "unauthenticated"}>
            {t("action.load_settings", "Load Settings")}
          </button>
          <button id="btn-backup" className="btn" type="button" onClick={handleBackup} disabled={!isAdmin}>
            {t("action.create_backup", "Create Verified Backup (Admin)")}
          </button>
        </div>
        <div className="form-grid" style={{ marginTop: 12 }}>
          <input
            id="inp-restore-path"
            value={restorePath}
            onChange={(e) => setRestorePath(e.target.value)}
            placeholder={t("reports.backup_path_placeholder", "Backup .sqlite3 path")}
            aria-label={t("reports.backup_path_aria", "Backup File Path")}
          />
          <input
            id="inp-restore-sha256"
            value={restoreSha256}
            onChange={(e) => setRestoreSha256(e.target.value)}
            placeholder={t("reports.backup_sha_placeholder", "Expected SHA-256")}
            aria-label={t("reports.backup_sha_aria", "Expected Backup SHA-256")}
          />
          <input
            id="inp-restore-logical"
            value={restoreLogicalHash}
            onChange={(e) => setRestoreLogicalHash(e.target.value)}
            placeholder={t("reports.backup_logical_placeholder", "Expected Logical Hash (optional)")}
            aria-label={t("reports.backup_logical_aria", "Expected Logical State Hash")}
          />
          <button id="btn-verify-backup" className="btn btn-secondary" type="button" onClick={handleVerifyBackup} disabled={!isAdmin || !restorePath || !restoreSha256}>
            {t("action.verify_backup", "Verify Backup (Staged)")}
          </button>
          <button id="btn-restore-backup" className="btn" type="button" onClick={handleRestoreBackup} disabled={!isAdmin || !restorePath || !restoreSha256}>
            {t("action.restore_backup", "Restore Verified Backup")}
          </button>
        </div>
        {audit && <pre id="audit-result" style={{ overflowX: "auto", fontSize: "0.82rem" }}>{JSON.stringify(audit, null, 2)}</pre>}
        {settings && <pre style={{ overflowX: "auto", fontSize: "0.82rem" }}>{JSON.stringify(settings, null, 2)}</pre>}
        {backupRes && <pre id="backup-result" style={{ overflowX: "auto", fontSize: "0.82rem" }}>{JSON.stringify(backupRes, null, 2)}</pre>}
        {verifyRes && <pre id="verify-backup-result" style={{ overflowX: "auto", fontSize: "0.82rem" }}>{JSON.stringify(verifyRes, null, 2)}</pre>}
        {restoreRes && <pre id="restore-result" style={{ overflowX: "auto", fontSize: "0.82rem" }}>{JSON.stringify(restoreRes, null, 2)}</pre>}
      </div>
    </section>
  );
};
