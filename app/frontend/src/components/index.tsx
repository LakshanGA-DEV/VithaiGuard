import React from "react";

export interface KpiCardProps {
  label: string;
  valueText: string;
  disclaimer?: string;
}

export const KpiCard: React.FC<KpiCardProps> = ({ label, valueText, disclaimer }) => (
  <div className="card" role="region" aria-label={label}>
    <div className="kpi-label">{label}</div>
    <div className="kpi-value">{valueText}</div>
    {disclaimer && <small className="kpi-label">{disclaimer}</small>}
  </div>
);

export interface StatusBadgeProps {
  status: "ELIGIBLE" | "QUARANTINED" | "DRAFT" | "APPROVED" | "BLOCKED";
  label: string;
}

export const StatusBadge: React.FC<StatusBadgeProps> = ({ status, label }) => {
  const cls =
    status === "ELIGIBLE" || status === "APPROVED"
      ? "badge badge-eligible"
      : status === "QUARANTINED" || status === "BLOCKED"
      ? "badge badge-quarantined"
      : "badge badge-draft";
  return <span className={cls}>{label}</span>;
};

export interface ExplanationPanelProps {
  title: string;
  eligibleGrams: number;
  fixedReserveGrams: number;
  allocatableGrams: number;
  reserveDeficitGrams: number;
  isMockIllustrative: boolean;
}

export const ExplanationPanel: React.FC<ExplanationPanelProps> = ({
  title,
  eligibleGrams,
  fixedReserveGrams,
  allocatableGrams,
  reserveDeficitGrams,
  isMockIllustrative,
}) => (
  <section className="explanation-box" aria-label={title}>
    <strong>{title}</strong>
    {isMockIllustrative && (
      <p><strong>Notice:</strong> Illustrative Lab Mock Only — Not Astra Production Engine.</p>
    )}
    <ul>
      <li>Eligible Pre-Reserve Stock: {eligibleGrams.toLocaleString("en-IN")} g</li>
      <li>Fixed Protected Emergency Reserve: {fixedReserveGrams.toLocaleString("en-IN")} g</li>
      <li>Allocatable Stock: {allocatableGrams.toLocaleString("en-IN")} g</li>
      {reserveDeficitGrams > 0 && (
        <li>Pre-Existing Reserve Deficit: {reserveDeficitGrams.toLocaleString("en-IN")} g</li>
      )}
    </ul>
  </section>
);

export interface ConfirmationDialogProps {
  open: boolean;
  title: string;
  summary: string;
  checked: boolean;
  onToggleChecked: (v: boolean) => void;
  onConfirm: () => void;
  onCancel: () => void;
}

export const ConfirmationDialog: React.FC<ConfirmationDialogProps> = ({
  open,
  title,
  summary,
  checked,
  onToggleChecked,
  onConfirm,
  onCancel,
}) => {
  if (!open) return null;
  return (
    <div className="dialog-backdrop open" role="dialog" aria-modal="true" aria-labelledby="vg-dlg-title">
      <div className="dialog-box">
        <h3 id="vg-dlg-title">{title}</h3>
        <p>{summary}</p>
        <label style={{ display: "flex", gap: 8, alignItems: "center", margin: "12px 0" }}>
          <input type="checkbox" checked={checked} onChange={(e) => onToggleChecked(e.target.checked)} />
          <span>Coordinator review confirmed (human approval required).</span>
        </label>
        <div className="toolbar">
          <button className="btn" type="button" disabled={!checked} onClick={onConfirm}>Confirm</button>
          <button className="btn btn-secondary" type="button" onClick={onCancel}>Cancel</button>
        </div>
      </div>
    </div>
  );
};
