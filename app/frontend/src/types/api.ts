export type UserRole = "unauthenticated" | "viewer" | "coordinator" | "administrator";

export interface SeasonRecord {
  season_id: string;
  seed_bank_id: string;
  season_code: string;
  season_name_en?: string;
  season_name_ta?: string;
  season_type?: string;
  local_start_date?: string;
  local_end_date?: string;
  start_date_local?: string;
  end_date_local?: string;
}

export interface SeedVariety {
  variety_id: string;
  variety_code: string;
  name_en: string;
  name_ta: string;
  crop_type: string;
  packet_grams_num: number;
  packet_grams_den: number;
  enforce_whole_packets: number;
}

export interface SeedLotSummary {
  lot_id: string;
  seed_bank_id: string;
  variety_id: string;
  lot_code: string;
  quality_test_status: string;
  distribution_eligibility: string;
  expiry_date_local: string | null;
  physical_mass_grams: number;
  committed_regen_reserved_grams: number;
  physical_commitment_deficit_grams: number;
  eligible_unreserved_grams: number;
  viability_proxy?: Record<string, unknown> | null;
}

export interface SeedRequestRecord {
  request_id: string;
  seed_bank_id: string;
  season_id: string;
  variety_id: string;
  anonymous_group_code: string;
  received_order: number;
  requested_grams: number;
  approved_min_grams: number;
  request_date_local: string;
  request_status: string;
  created_at_utc: string;
  fulfilled_grams?: number;
  remaining_grams?: number;
}

export interface LoanRecord {
  loan_id: string;
  seed_bank_id: string;
  season_id: string;
  request_id: string;
  lot_id: string;
  issued_grams: number;
  contractual_due_grams: number;
  waived_grams: number;
  credited_grams?: number;
  outstanding_grams?: number;
  loan_status: string;
  issue_date_local: string;
  due_date_local: string;
}

export interface AuditEventRecord {
  event_id?: string;
  audit_id?: string;
  action_type?: string;
  entity_type?: string;
  entity_id?: string;
  actor_id?: string;
  actor_role?: string;
  event_timestamp_utc?: string;
  [key: string]: unknown;
}

export interface OperationalSnapshot {
  asOfDateLocal: string;
  dbMode: string;
  syntheticOnlyCandidate: boolean;
  bank: {
    seed_bank_id: string;
    name_en: string;
    name_ta?: string;
    global_revision: number;
  };
  seasons: SeasonRecord[];
  varieties: SeedVariety[];
  lots: SeedLotSummary[];
  reserves: Array<Record<string, unknown>>;
  requests: SeedRequestRecord[];
  proposals: Array<Record<string, unknown>>;
  loans: LoanRecord[];
  auditEvents: AuditEventRecord[];
}

// Strict Backend Request DTOs (v0.8.1)
export interface BootstrapCredentialsDto {
  coordinatorCredential: string;
  adminCredential: string;
}

export interface SeedRequestCreateDto {
  seasonId: string;
  varietyId: string;
  anonymousGroupCode: string;
  requestedGrams: number;
  approvedMinGrams: number;
  requestDateLocal: string;
}

export interface SimulationShockStateDto {
  stateId: string;
  probability: number;
  requestedGrams: number;
  lossFraction: number;
  returnFraction: number;
  acceptedFraction: number;
  delaySeasons: number;
}

export interface SimulationPreviewDto {
  seasonId?: string;
  varietyId?: string;
  openingReceiptsInTransit: boolean;
  scenario: {
    scenarioVersion: string;
    randomSeed: number;
    numPaths: number;
    targetHalfWidth: number;
    horizonSeasons: number;
    returnLagSeasons: number;
    harvestPerWithdrawnGram: number;
    exogenousShockSpec: {
      modelVersion: string;
      states: SimulationShockStateDto[];
    };
  };
}

export interface ConservationSourceDto {
  sourceLotId: string;
  windowDaysRemaining: number;
}

export interface ConservationPreviewDto {
  targetSeasonId: string;
  sources: Record<string, ConservationSourceDto>;
  netPlotSlots: number;
}

export interface BackupVerifyDto {
  backupPath: string;
  expectedSha256: string;
  expectedLogicalHash?: string;
}

export interface BackupRestoreDto {
  backupPath: string;
  expectedSha256: string;
  expectedLogicalHash?: string;
  confirmOverwriteLiveDb: boolean;
}

export interface AuditVerifyResult {
  schemaVersion: string;
  dbMode: string;
  asOfDateLocal: string;
  consistent: boolean;
  errorCount: number;
  findings: Array<{ code: string; id: string; severity: string }>;
  auditChain: {
    valid: boolean;
    eventCount: number;
    invalidEntries: unknown[];
    note: string;
  };
}

export interface ImportPreviewResponse {
  templateId: string;
  format: string;
  dbMode: string;
  baseRevision: number;
  rowCount: number;
  valid: boolean;
  canCommit: boolean;
  errors: Array<{ row: number; field: string; code: string; message: string }>;
  warnings: Array<{ row: number; field: string; code: string; message: string }>;
  previewDigest: string;
  payloadDigest: string;
}

export interface AdjustmentCreateDto {
  lotId: string;
  seasonId: string;
  eventKind: "PHYSICAL_LOSS" | "REVERSAL_CORRECTION";
  deltaGrams: number;
  reasonText: string;
  counterEntryMovementId?: string | null;
}

export interface StorageLot {
  lotId: string;
  lotCode: string;
  varietyId: string;
  grams: number;
  germinationPct: number | null;
  previousGerminationPct: number | null;
  lastTestDate: string | null;
  retestBy: string | null;
  moisturePct: number | null;
  moistureDate: string | null;
  moistureLimitPct: number | null;
  actions: string[];
}

export interface VarietyCard {
  varietyId: string;
  contributorCode: string;
  originPlace: string;
  conditions: Record<string, string>;
  durationMinDays: number | null;
  durationMaxDays: number | null;
  growingNote: string;
  useNote: string;
  sourceText: string;
  consentToShare: boolean;
  version: number;
  savedAtUtc: string;
  missing: string[];
}

export interface FieldMatchResult {
  conditions: string[];
  maxDays: number | null;
  matches: Array<{
    varietyId: string;
    met: Record<string, string>;
    notRecorded: string[];
    durationMinDays: number | null;
    durationMaxDays: number | null;
    fitsTime: boolean | null;
    availableGrams: number | null;
    sourceText: string;
    growingNote: string;
  }>;
  withoutCard: string[];
}
