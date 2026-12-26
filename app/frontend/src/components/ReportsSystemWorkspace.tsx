import React, { useState } from "react";
import { vithaiApi } from "../api/client";
import type { AuditVerifyResult, ImportPreviewResponse, UserRole } from "../types/api";
import { Field, ResultCard, TechnicalDetails, asList, asNumber, asRecord, codeLabel, grams, errorText } from "./ui";

export interface BackupIdentityState {
  backupPath: string;
  expectedSha256: string;
  expectedLogicalHash: string;
}

interface Props {
  role: UserRole;
  csrfToken: string;
  t: (k: string, fb?: string, params?: Record<string, string | number>) => string;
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

  const [confirmRestore, setConfirmRestore] = useState(false);

  const canWrite = role === "coordinator" || role === "administrator";
  const isAdmin = role === "administrator";

  // A check result belongs to one file and one kind of record.
  function forgetPreview() {
    setPreview(null);
    setCommitRes(null);
  }

  function handleFileUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = ""; // lets the same file be chosen again after it was corrected
    if (!file) return;
    forgetPreview();
    setUploadedFileName(file.name);
    const reader = new FileReader();
    if (file.name.toLowerCase().endsWith(".xlsx")) {
      reader.onload = () => {
        const res = String(reader.result ?? "");
        const b64 = res.includes(",") ? res.split(",")[1] : res;
        setXlsxBase64(b64);
        setCsvText("");
        onNotify(t("reports.xlsx_loaded", "File loaded."));
      };
      reader.readAsDataURL(file);
    } else {
      reader.onload = () => {
        setCsvText(String(reader.result ?? ""));
        setXlsxBase64("");
        onNotify(t("reports.csv_loaded", "File loaded."));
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
        t("reports.preview_done", "File checked."),
        !res.valid
      );
    } catch (err) {
      onNotify(errorText(t, err, t("reports.preview_failed", "Preview failed")), true);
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
      setPreview(null);
      await onRefresh();
      onNotify(t("reports.commit_done", "File imported."));
    } catch (err) {
      onNotify(errorText(t, err, t("reports.commit_failed", "Commit failed")), true);
    }
  }

  async function handleVerifyAudit() {
    try {
      const res = await vithaiApi.verifyAudit();
      setAudit(res);
      onNotify(
        t("reports.audit_done", "Record check finished."),
        !res.consistent
      );
    } catch (err) {
      onNotify(errorText(t, err, t("reports.audit_failed", "Audit verification failed")), true);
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
      onNotify(errorText(t, err, t("reports.backup_failed", "Backup failed")), true);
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
      onNotify(errorText(t, err, t("reports.verify_backup_failed", "Staged backup verification failed")), true);
    }
  }

  async function handleRestoreBackup() {
    setConfirmRestore(false);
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
      onNotify(errorText(t, err, t("reports.restore_failed", "Backup restore failed")), true);
    }
  }

  const templates: Array<[string, string]> = [
    ["TPL-01", t("tpl.01", "Seed received (adds stock)")],
    ["TPL-02", t("tpl.02", "Old loans (check only)")],
    ["TPL-03", t("tpl.03", "Returns (locked)")],
    ["TPL-04", t("tpl.04", "Germination tests (adds records)")],
    ["TPL-05", t("tpl.05", "Farmer requests (adds records)")],
    ["TPL-06", t("tpl.06", "Seed lost (reduces stock)")],
    ["TPL-07", t("tpl.07", "Grow-out records (check only)")],
    ["TPL-08", t("tpl.08", "Past summaries (compare only)")],
  ];
  const previewIssues = preview ? [...asList(preview.errors), ...asList(preview.warnings)] : [];
  const backup = asRecord(backupRes);
  const verifiedState = asRecord(verifyRes?.logicalState);

  return (
    <section id="tab-reports" role="tabpanel" aria-label={t("nav.reports", "Reports & System")}>
      <div className="card">
        <h2>{t("reports.import_title", "Bring in records from a spreadsheet")}</h2>
        <p>{t("reports.import_help", "Choose the kind of record, pick a CSV or Excel file, check it, then import. A file with any mistake is not imported at all.")}</p>
        <div className="form-grid">
          <Field label={t("reports.template_aria", "Kind of record")}>
            <select id="sel-import-template" value={templateId} onChange={(e) => { setTemplateId(e.target.value); forgetPreview(); }}>
              {templates.map(([id, label]) => <option key={id} value={id}>{label} · {id}</option>)}
            </select>
          </Field>
          <Field label={t("reports.upload_file", "CSV or Excel file")}>
            <input
              id="inp-import-file"
              type="file"
              accept=".xlsx,.csv,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
              onChange={handleFileUpload}
            />
          </Field>
        </div>
        {uploadedFileName && <p className="kpi-label">{t("reports.loaded_file", "Loaded file")}: {uploadedFileName}</p>}
        <textarea
          id="txt-import-csv"
          rows={4}
          value={csvText}
          onChange={(e) => {
            setCsvText(e.target.value);
            forgetPreview();
            setUploadedFileName("");
            if (e.target.value) setXlsxBase64("");
          }}
          placeholder={t("reports.csv_placeholder", "Or paste CSV text here (English or Tamil headings)")}
          aria-label={t("reports.csv_aria", "CSV text")}
        />
        <div className="toolbar">
          <button id="btn-import-preview" className="btn" type="button" onClick={handlePreview} disabled={!canWrite || (!csvText.trim() && !xlsxBase64)}>
            {t("action.preview_import", "Check the file")}
          </button>
          <button id="btn-import-commit" className="btn btn-secondary" type="button" onClick={handleCommit} disabled={!canWrite || !preview?.canCommit}>
            {t("action.commit_import", "Import")}
          </button>
        </div>
        {preview && (
          <>
            <ResultCard
              tone={!preview.valid ? "bad" : preview.canCommit ? "good" : "info"}
              title={
                !preview.valid
                  ? t("import.has_errors", "Please fix {count} problem(s) first", { count: preview.errors.length })
                  : preview.canCommit
                    ? t("import.ready", "{count} row(s) ready to import", { count: preview.rowCount })
                    : t("import.review_only", "{count} row(s) checked. This kind of file cannot be imported.", { count: preview.rowCount })
              }
            >
              {previewIssues.length > 0 && (
                <ul>
                  {previewIssues.map((e, i) => (
                    <li key={i}>{t("import.row", "Row {row}", { row: asNumber(e.row) })}: {t(`import.${String(e.code).split(":")[0]}`, String(e.message))}</li>
                  ))}
                </ul>
              )}
            </ResultCard>
            <TechnicalDetails t={t} id="import-preview-result" data={preview} />
          </>
        )}
        {commitRes && (
          <>
            <ResultCard tone="good" title={t("import.done", "{count} row(s) imported", { count: asNumber(commitRes.importedRows) })} />
            <TechnicalDetails t={t} id="import-commit-result" data={commitRes} />
          </>
        )}
      </div>

      <div className="card">
        <h2>{t("reports.system_title", "Reports, checks and backup")}</h2>
        <div className="toolbar">
          <a id="btn-export-csv" className="btn" href="/v1/exports/inventory.csv">{t("action.export_csv", "Download stock list (CSV)")}</a>
          <button className="btn btn-secondary" type="button" onClick={handleVerifyAudit} disabled={role === "unauthenticated"}>
            {t("action.verify_audit", "Check records for tampering")}
          </button>
          <button className="btn btn-secondary" type="button" onClick={async () => setSettings(await vithaiApi.getSettings())} disabled={role === "unauthenticated"}>
            {t("action.load_settings", "Show settings")}
          </button>
          <button id="btn-backup" className="btn" type="button" onClick={handleBackup} disabled={!isAdmin}>
            {t("action.create_backup", "Make a backup (administrator)")}
          </button>
        </div>

        {audit && (
          <>
            <ResultCard
              tone={audit.consistent && audit.auditChain.valid ? "good" : "bad"}
              title={
                audit.consistent && audit.auditChain.valid
                  ? t("audit.ok", "Records are consistent ({count} history entries checked)", { count: audit.auditChain.eventCount })
                  : t("audit.problem", "A problem was found in the records ({count})", { count: audit.errorCount })
              }
            />
            <TechnicalDetails t={t} id="audit-result" data={audit} />
          </>
        )}
        {settings && (
          <>
            <ResultCard tone="info" title={t("settings.title", "Settings and locked rules")}>
              <ul>
                {asList(settings.unapprovedPoliciesBlocked).map((p, i) => (
                  <li key={i}><strong>{String(p.id)}</strong>: {String(p.scope)} ({codeLabel(t, p.status)})</li>
                ))}
              </ul>
            </ResultCard>
            <TechnicalDetails t={t} data={settings} />
          </>
        )}
        {backupRes && (
          <>
            <ResultCard tone="good" title={t("backup.done", "Backup saved")}>
              <p>{String(backup.backupFilename ?? "")}</p>
              <p className="field-hint">{t("backup.unencrypted", "The backup file is not encrypted. Keep it somewhere safe.")}</p>
            </ResultCard>
            <TechnicalDetails t={t} id="backup-result" data={backupRes} />
          </>
        )}

        <h3>{t("backup.restore_title", "Go back to a backup")}</h3>
        <p>{t("backup.restore_help", "After you make a backup, these boxes fill in by themselves.")}</p>
        <div className="form-grid">
          <Field label={t("reports.backup_path_aria", "Backup file")}>
            <input id="inp-restore-path" value={restorePath} onChange={(e) => { setRestorePath(e.target.value); setConfirmRestore(false); }} />
          </Field>
          <Field label={t("reports.backup_sha_aria", "File fingerprint (SHA-256)")}>
            <input id="inp-restore-sha256" value={restoreSha256} onChange={(e) => { setRestoreSha256(e.target.value); setConfirmRestore(false); }} />
          </Field>
          <Field label={t("reports.backup_logical_aria", "Records fingerprint (optional)")}>
            <input id="inp-restore-logical" value={restoreLogicalHash} onChange={(e) => { setRestoreLogicalHash(e.target.value); setConfirmRestore(false); }} />
          </Field>
        </div>
        <div className="toolbar">
          <button id="btn-verify-backup" className="btn btn-secondary" type="button" onClick={handleVerifyBackup} disabled={!isAdmin || !restorePath || !restoreSha256}>
            {t("action.verify_backup", "Check the backup (changes nothing)")}
          </button>
          <button id="btn-restore-backup" className="btn btn-danger" type="button" onClick={() => setConfirmRestore(true)} disabled={!isAdmin || !restorePath || !restoreSha256}>
            {t("action.restore_backup", "Restore this backup")}
          </button>
        </div>
        {confirmRestore && (
          <div className="alert alert-error" role="alertdialog" aria-label={t("backup.confirm_title", "Replace current records?")}>
            <strong className="result-title">{t("backup.confirm_title", "Replace current records?")}</strong>
            <p>{t("backup.confirm_text", "Everything recorded after this backup will be replaced. A safety copy of the current records is saved first.")}</p>
            <div className="toolbar">
              <button id="btn-restore-confirm" className="btn btn-danger" type="button" onClick={handleRestoreBackup}>
                {t("backup.confirm_yes", "Yes, replace the records")}
              </button>
              <button className="btn btn-secondary" type="button" onClick={() => setConfirmRestore(false)}>
                {t("backup.confirm_no", "Cancel")}
              </button>
            </div>
          </div>
        )}
        {verifyRes && (
          <>
            <ResultCard tone={verifyRes.verified ? "good" : "bad"} title={t("backup.verified", "Backup checked and readable")}>
              <p>
                {t("backup.contents", "Contains {grams} of seed, {loans} loan(s) and {events} history entries.", {
                  grams: grams(verifiedState.totalPhysicalGrams),
                  loans: asNumber(verifiedState.loanCount),
                  events: asNumber(verifiedState.auditEventCount),
                })}
              </p>
            </ResultCard>
            <TechnicalDetails t={t} id="verify-backup-result" data={verifyRes} />
          </>
        )}
        {restoreRes && (
          <>
            <ResultCard tone="good" title={t("backup.restored", "Backup restored")}>
              <p>{t("backup.safety_copy", "Safety copy of the earlier records:")} <code>{String(restoreRes.preRestoreSafetyBackup ?? "")}</code></p>
            </ResultCard>
            <TechnicalDetails t={t} id="restore-result" data={restoreRes} />
          </>
        )}
      </div>
    </section>
  );
};
