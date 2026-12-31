import type {
  AdjustmentCreateDto,
  AuditVerifyResult,
  BackupRestoreDto,
  BackupVerifyDto,
  BootstrapCredentialsDto,
  ConservationPreviewDto,
  FieldMatchResult,
  ImportPreviewResponse,
  OperationalSnapshot,
  SeedRequestCreateDto,
  SimulationPreviewDto,
  StorageLot,
  UserRole,
  VarietyCard,
} from "../types/api";

export class ApiError extends Error {
  status: number;
  code: string;
  details: unknown;
  /** Dictionary key for this refusal, so it can be shown in the chosen language. */
  localeKey: string;
  constructor(status: number, code: string, message: string, details?: unknown) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
    const key = details !== null && typeof details === "object" ? (details as Record<string, unknown>).localeKey : undefined;
    this.localeKey = typeof key === "string" ? key : `error.${code.toLowerCase()}`;
  }
}

export interface ApiRequestOptions {
  method?: "GET" | "POST" | "PATCH" | "PUT" | "DELETE";
  body?: unknown;
  csrfToken?: string;
  idempotencyKey?: string;
  experimentalPolicyHeader?: string;
  cache?: RequestCache;
}

export async function apiRequest<T = Record<string, unknown>>(
  path: string,
  opts: ApiRequestOptions = {}
): Promise<T> {
  const headers: Record<string, string> = {};
  if (opts.body !== undefined) {
    headers["Content-Type"] = "application/json";
  }
  if (opts.csrfToken) {
    headers["X-VG-CSRF"] = opts.csrfToken;
  }
  if (opts.idempotencyKey) {
    headers["Idempotency-Key"] = opts.idempotencyKey;
  }
  if (opts.experimentalPolicyHeader) {
    headers["X-VG-EXPERIMENTAL-POLICY"] = opts.experimentalPolicyHeader;
  }

  const res = await fetch(path, {
    method: opts.method ?? "GET",
    credentials: "include",
    ...(opts.cache ? { cache: opts.cache } : {}),
    headers,
    body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
  });

  const text = await res.text();
  let parsed: Record<string, unknown> = {};
  try {
    parsed = text ? (JSON.parse(text) as Record<string, unknown>) : {};
  } catch {
    parsed = { message: text };
  }

  if (!res.ok) {
    if (Array.isArray(parsed.detail)) {
      // The server refused the form before saving anything and lists the fields at fault.
      const fields = parsed.detail.map((d: { loc?: unknown[] }) => String(d.loc?.[d.loc.length - 1] ?? "")).filter(Boolean);
      throw new ApiError(res.status, "VALIDATION_ERROR", `Please check: ${[...new Set(fields)].join(", ")}`, { fields: parsed.detail });
    }
    const detail = (parsed.detail as Record<string, unknown> | string | undefined) ?? parsed;
    const code =
      typeof detail === "object" && detail !== null
        ? String(detail.errorCode ?? detail.code ?? `HTTP_${res.status}`)
        : `HTTP_${res.status}`;
    const message =
      typeof detail === "object" && detail !== null
        ? String(detail.message ?? JSON.stringify(detail))
        : String(detail ?? res.statusText);
    throw new ApiError(res.status, code, message, detail);
  }
  return parsed as T;
}

export const vithaiApi = {
  getHealth: () => apiRequest<Record<string, unknown>>("/v1/health", { cache: "no-store" }),
  getLocale: (lang: "en" | "ta") => apiRequest<Record<string, string>>(`/v1/locales/${lang}`),
  exchangeToken: (launcherToken: string) =>
    apiRequest<{ role: UserRole; csrfToken: string; credentialsConfigured?: boolean }>("/v1/auth/exchange", {
      method: "POST",
      body: { launcherToken },
    }),
  bootstrapCredentials: (csrfToken: string, payload: BootstrapCredentialsDto) =>
    apiRequest<{ status: string; credentialsConfigured: boolean }>("/v1/auth/bootstrap-credentials", {
      method: "POST",
      csrfToken,
      body: payload,
    }),
  unlockRole: (csrfToken: string, role: "coordinator" | "administrator", credential: string) =>
    apiRequest<{ role: UserRole; csrfToken?: string }>("/v1/auth/unlock", {
      method: "POST",
      csrfToken,
      body: { role, credential },
    }),
  logout: (csrfToken: string) =>
    apiRequest<{ status: string }>("/v1/auth/logout", { method: "POST", csrfToken }),
  getSnapshot: () => apiRequest<OperationalSnapshot>("/v1/snapshot"),
  createVariety: (csrfToken: string, payload: Record<string, unknown>, idempotencyKey: string) =>
    apiRequest("/v1/varieties", { method: "POST", csrfToken, idempotencyKey, body: payload }),
  createReceipt: (csrfToken: string, payload: Record<string, unknown>, idempotencyKey: string) =>
    apiRequest("/v1/receipts", { method: "POST", csrfToken, idempotencyKey, body: payload }),
  createQualityTest: (csrfToken: string, payload: Record<string, unknown>, idempotencyKey: string) =>
    apiRequest("/v1/tests", { method: "POST", csrfToken, idempotencyKey, body: payload }),
  createAdjustment: (csrfToken: string, payload: AdjustmentCreateDto, idempotencyKey: string) =>
    apiRequest<{ movementId: string; eventKind: string; deltaGrams: number }>("/v1/adjustments", {
      method: "POST",
      csrfToken,
      idempotencyKey,
      body: payload,
    }),
  createRequest: (csrfToken: string, payload: SeedRequestCreateDto, idempotencyKey: string) =>
    apiRequest<{ requestId: string; receivedOrder: number; status: string }>("/v1/requests", {
      method: "POST",
      csrfToken,
      idempotencyKey,
      body: payload,
    }),
  updateRequestStatus: (csrfToken: string, requestId: string, requestStatus: string) =>
    apiRequest(`/v1/requests/${encodeURIComponent(requestId)}/status`, {
      method: "PATCH",
      csrfToken,
      body: { requestStatus },
    }),
  draftAllocation: (csrfToken: string, payload: Record<string, unknown>) =>
    apiRequest<{ proposalId: string; summary: Record<string, unknown> }>("/v1/planning/allocation/draft", {
      method: "POST",
      csrfToken,
      body: payload,
    }),
  approveAllocation: (csrfToken: string, proposalId: string, expectedRevision: number, idempotencyKey: string) =>
    apiRequest(`/v1/planning/allocation/${encodeURIComponent(proposalId)}/approve`, {
      method: "POST",
      csrfToken,
      idempotencyKey,
      body: { expectedRevision },
    }),
  waiveLoan: (csrfToken: string, loanId: string, payload: Record<string, unknown>, idempotencyKey: string) =>
    apiRequest(`/v1/loans/${encodeURIComponent(loanId)}/waive`, {
      method: "POST",
      csrfToken,
      idempotencyKey,
      body: payload,
    }),
  getReservePreview: (varietyId = "var-1", seasonId = "sea-1") =>
    apiRequest<Record<string, unknown>>(`/v1/planning/reserve/preview?${new URLSearchParams({ varietyId, seasonId })}`),
  setReserve: (csrfToken: string, payload: { varietyId: string; seasonId: string; reserveGrams: number; rationale: string }) =>
    apiRequest<{ reservePolicyId: string; reserveGrams: number }>("/v1/reserves", { method: "POST", csrfToken, body: payload }),
  previewSimulation: (csrfToken: string, payload: SimulationPreviewDto) =>
    apiRequest<Record<string, unknown>>("/v1/planning/simulation/preview", {
      method: "POST",
      csrfToken,
      body: payload,
    }),
  previewConservation: (csrfToken: string, payload: ConservationPreviewDto) =>
    apiRequest<Record<string, unknown>>("/v1/planning/conservation/preview", {
      method: "POST",
      csrfToken,
      body: payload,
    }),
  getRegenerations: () => apiRequest<{ reservations: Array<Record<string, unknown>> }>("/v1/regeneration/reservations"),
  createRegeneration: (csrfToken: string, payload: Record<string, unknown>, idempotencyKey: string) =>
    apiRequest("/v1/regeneration/reservations", { method: "POST", csrfToken, idempotencyKey, body: payload }),
  previewImport: (csrfToken: string, payload: { csvText?: string; xlsxBase64?: string; templateId?: string }) =>
    apiRequest<ImportPreviewResponse>("/v1/imports/preview", { method: "POST", csrfToken, body: payload }),
  commitImport: (csrfToken: string, payload: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>("/v1/imports/commit", { method: "POST", csrfToken, body: payload }),
  getStorageCheck: () => apiRequest<{ asOfDateLocal: string; lots: StorageLot[] }>("/v1/seed-care/storage"),
  getVarietyCards: () => apiRequest<{ cards: VarietyCard[]; detailCount: number }>("/v1/variety-cards"),
  saveVarietyCard: (csrfToken: string, payload: Record<string, unknown>) =>
    apiRequest<{ cardId: string; version: number }>("/v1/variety-cards", { method: "POST", csrfToken, body: payload }),
  getFieldMatch: (conditions: string[], maxDays: string) =>
    apiRequest<FieldMatchResult>(`/v1/field-match?${new URLSearchParams({ conditions: conditions.join(","), ...(maxDays ? { maxDays } : {}) })}`),
  verifyAudit: () => apiRequest<AuditVerifyResult>("/v1/audit/verify"),
  getSettings: () => apiRequest<Record<string, unknown>>("/v1/settings"),
  createBackup: (csrfToken: string) =>
    apiRequest<Record<string, unknown>>("/v1/recovery/backup", { method: "POST", csrfToken, body: {} }),
  verifyBackup: (csrfToken: string, payload: BackupVerifyDto) =>
    apiRequest<Record<string, unknown>>("/v1/recovery/verify", { method: "POST", csrfToken, body: payload }),
  restoreBackup: (csrfToken: string, payload: BackupRestoreDto) =>
    apiRequest<Record<string, unknown>>("/v1/recovery/restore", { method: "POST", csrfToken, body: payload }),
  // Isolated synthetic experimental endpoints (strictly gated)
  c05Intake: (csrfToken: string, payload: Record<string, unknown>, idempotencyKey: string) =>
    apiRequest("/v1/experimental/c05/intake", {
      method: "POST",
      csrfToken,
      idempotencyKey,
      experimentalPolicyHeader: "C05-SYNTHETIC-ONLY",
      body: payload,
    }),
  c05Resolve: (csrfToken: string, intakeId: string, payload: Record<string, unknown>, idempotencyKey: string) =>
    apiRequest(`/v1/experimental/c05/intakes/${encodeURIComponent(intakeId)}/resolve`, {
      method: "POST",
      csrfToken,
      idempotencyKey,
      experimentalPolicyHeader: "C05-SYNTHETIC-ONLY",
      body: payload,
    }),
  bPartPreview: (csrfToken: string, payload: Record<string, unknown>) =>
    apiRequest("/v1/experimental/b-part/preview", {
      method: "POST",
      csrfToken,
      experimentalPolicyHeader: "B-PART-SYNTHETIC-ONLY",
      body: payload,
    }),
  bPartApply: (csrfToken: string, payload: Record<string, unknown>, idempotencyKey: string) =>
    apiRequest("/v1/experimental/b-part/apply", {
      method: "POST",
      csrfToken,
      idempotencyKey,
      experimentalPolicyHeader: "B-PART-SYNTHETIC-ONLY",
      body: payload,
    }),
};
