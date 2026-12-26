import React from "react";
import { ApiError } from "../api/client";
import type { SeedLotSummary, SeedVariety } from "../types/api";

/** Small shared pieces that turn server records into plain, bilingual text. */
export type Translate = (k: string, fb?: string, params?: Record<string, string | number>) => string;

export function asRecord(v: unknown): Record<string, unknown> {
  return v !== null && typeof v === "object" && !Array.isArray(v) ? (v as Record<string, unknown>) : {};
}

export function asList(v: unknown): Array<Record<string, unknown>> {
  return Array.isArray(v) ? v.map(asRecord) : [];
}

export function asNumber(v: unknown): number {
  return typeof v === "number" && Number.isFinite(v) ? v : 0;
}

export function grams(v: unknown): string {
  return `${asNumber(v).toLocaleString("en-IN")} g`;
}

export function prettyCode(code: string): string {
  const s = code.replace(/_/g, " ").toLowerCase();
  return s.charAt(0).toUpperCase() + s.slice(1);
}

/** Plain-language label for a stored status or event code. Unknown codes are only tidied up. */
export function codeLabel(t: Translate, code: unknown): string {
  const c = String(code ?? "");
  return c ? t(`code.${c}`, prettyCode(c)) : "—";
}

export function varietyName(t: Translate, varieties: SeedVariety[], id: string): string {
  const v = varieties.find((x) => x.variety_id === id);
  if (!v) return id;
  return (t("lang.code", "en") === "ta" ? v.name_ta : v.name_en) || v.name_en || id;
}

export function lotCode(lots: SeedLotSummary[], id: string): string {
  return lots.find((l) => l.lot_id === id)?.lot_code ?? id;
}

/** A refusal in the chosen language; the server's own words are the fallback. */
export function errorText(t: Translate, err: unknown, fallback: string): string {
  if (err instanceof ApiError) return t(err.localeKey, err.message);
  // fetch() rejects with a TypeError when the local program is not running.
  if (err instanceof TypeError) return t("error.offline", "VithaiGuard is not answering. Check that its window is still open, then try again.");
  return err instanceof Error ? err.message : fallback;
}

/** Engine reason text without its leading "CODE:" prefix. */
export function reasonText(t: Translate, code: unknown, params?: unknown): string {
  const c = String(code ?? "");
  const p = Object.fromEntries(
    Object.entries(asRecord(params)).map(([k, v]) => [k, k.endsWith("Grams") && typeof v === "number" ? v.toLocaleString("en-IN") : (v as string | number)])
  );
  return t(`astra.code.${c}`, prettyCode(c), p).replace(/^[A-Z_]+:\s*/, "");
}

export const Field: React.FC<{ label: string; hint?: string; children: React.ReactNode }> = ({ label, hint, children }) => (
  <label className="field">
    <span className="field-label">{label}</span>
    {children}
    {hint && <span className="field-hint">{hint}</span>}
  </label>
);

export const ResultCard: React.FC<{ tone: "good" | "bad" | "info"; title: string; children?: React.ReactNode }> = ({ tone, title, children }) => (
  <div className={`result result-${tone}`} role="status">
    <strong className="result-title">
      <span aria-hidden="true">{tone === "good" ? "✓" : tone === "bad" ? "!" : "i"}</span> {title}
    </strong>
    {children}
  </div>
);

/** The exact server record stays available for auditors, folded away by default. */
export const TechnicalDetails: React.FC<{ t: Translate; id?: string; data?: unknown; children?: React.ReactNode }> = ({ t, id, data, children }) => (
  <details className="tech">
    <summary>{t("ui.technical_details", "Technical details")}</summary>
    {children}
    {data !== undefined && data !== null && <pre id={id}>{JSON.stringify(data, null, 2)}</pre>}
  </details>
);

export const ErrorResult: React.FC<{ t: Translate; message: unknown }> = ({ t, message }) => (
  <ResultCard tone="bad" title={t("ui.not_saved", "Not saved")}>
    <p>{String(message)}</p>
  </ResultCard>
);
