-- VithaiGuard — PROVISIONAL_DATABASE_SCHEMA.sql
-- Schema Version: 0.2.1-provisional (Neon Phase 2.1 x Astra 6.2 v0.1)
-- Engine: SQLite 3.35+ (explicit storage-class CHECK constraints, WAL mode, Foreign Keys enforced)
-- Isolation Policy: Real operational records and Synthetic demo/benchmark records MUST reside
-- in physically separate SQLite database files (db_mode = 'REAL_OPERATIONAL' vs 'SYNTHETIC_ISOLATED').
-- Status: PROVISIONAL — Pending Astra 6.2 hardened specification and Project Lead schema freeze.

PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;
PRAGMA synchronous = FULL;
PRAGMA busy_timeout = 5000;

-- ============================================================================
-- 1. DATABASE METADATA, ISOLATION & GLOBAL REVISION
-- ============================================================================

CREATE TABLE IF NOT EXISTS db_metadata (
    singleton_id INTEGER PRIMARY KEY CHECK (singleton_id = 1),
    schema_version TEXT NOT NULL,
    db_mode TEXT NOT NULL CHECK (db_mode IN ('REAL_OPERATIONAL', 'SYNTHETIC_ISOLATED')),
    created_at_utc TEXT NOT NULL,
    timezone_iana TEXT NOT NULL DEFAULT 'Asia/Kolkata'
);

CREATE TABLE IF NOT EXISTS schema_migrations (
    version TEXT NOT NULL PRIMARY KEY,
    applied_at_utc TEXT NOT NULL,
    checksum_sha256 TEXT NOT NULL,
    description TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS seed_banks (
    seed_bank_id TEXT NOT NULL PRIMARY KEY,
    bank_code TEXT NOT NULL UNIQUE,
    name_en TEXT NOT NULL CHECK (length(trim(name_en)) >= 2),
    name_ta TEXT,
    district TEXT NOT NULL,
    block_taluk TEXT,
    village_name TEXT NOT NULL,
    storage_type TEXT NOT NULL CHECK (storage_type IN (
        'AMBIENT_EARTHEN', 'AMBIENT_METAL_BIN', 'HERMETIC_BAG', 'COOL_CHAMBER', 'OTHER'
    )),
    global_revision INTEGER CHECK (global_revision IS NULL OR typeof(global_revision)='integer') NOT NULL DEFAULT 0 CHECK (global_revision >= 0),
    is_archived INTEGER CHECK (is_archived IS NULL OR typeof(is_archived)='integer') NOT NULL DEFAULT 0 CHECK (is_archived IN (0, 1)),
    created_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS bank_policies (
    policy_id TEXT NOT NULL PRIMARY KEY,
    seed_bank_id TEXT NOT NULL REFERENCES seed_banks(seed_bank_id) ON DELETE RESTRICT,
    policy_version INTEGER CHECK (policy_version IS NULL OR typeof(policy_version)='integer') NOT NULL CHECK (policy_version >= 1),
    default_repayment_multiplier_num INTEGER CHECK (default_repayment_multiplier_num IS NULL OR typeof(default_repayment_multiplier_num)='integer') NOT NULL CHECK (default_repayment_multiplier_num >= 1),
    default_repayment_multiplier_den INTEGER CHECK (default_repayment_multiplier_den IS NULL OR typeof(default_repayment_multiplier_den)='integer') NOT NULL CHECK (default_repayment_multiplier_den >= 1),
    allow_excess_return INTEGER CHECK (allow_excess_return IS NULL OR typeof(allow_excess_return)='integer') NOT NULL DEFAULT 1 CHECK (allow_excess_return IN (0, 1)),
    late_return_settlement_rule TEXT NOT NULL CHECK (late_return_settlement_rule IN (
        'CARRY_OPEN', 'CONVERT_NEXT_SEASON', 'COORDINATOR_REVIEW'
    )),
    tie_break_rule TEXT NOT NULL CHECK (tie_break_rule IN (
        'RECEIVED_ORDER', 'STABLE_GROUP_ID', 'SEASONAL_ROTATION'
    )),
    effective_from_date TEXT NOT NULL,
    rationale TEXT NOT NULL CHECK (length(trim(rationale)) >= 5),
    is_active INTEGER CHECK (is_active IS NULL OR typeof(is_active)='integer') NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at_utc TEXT NOT NULL,
    UNIQUE (seed_bank_id, policy_version)
);

-- ============================================================================
-- 2. VARIETIES, PACKET CONVERSIONS & SEASONS
-- ============================================================================

CREATE TABLE IF NOT EXISTS seed_varieties (
    variety_id TEXT NOT NULL PRIMARY KEY,
    seed_bank_id TEXT NOT NULL REFERENCES seed_banks(seed_bank_id) ON DELETE RESTRICT,
    variety_code TEXT NOT NULL,
    crop_type TEXT NOT NULL,
    name_en TEXT NOT NULL CHECK (length(trim(name_en)) >= 2),
    name_ta TEXT,
    local_aliases_json TEXT NOT NULL DEFAULT '[]',
    botanical_name TEXT,
    variety_category TEXT NOT NULL CHECK (variety_category IN (
        'TRADITIONAL_LANDRACE', 'IMPROVED_OPV', 'NOTIFIED_PUBLIC', 'WILD_RELATIVE'
    )),
    local_rarity_class TEXT NOT NULL DEFAULT 'UNCLASSIFIED' CHECK (local_rarity_class IN (
        'COMMON', 'MODERATE', 'RARE', 'CRITICALLY_RARE', 'UNCLASSIFIED'
    )),
    -- Exact rational packet conversion: packet_grams = packet_grams_num / packet_grams_den
    -- NULL indicates divisible bulk gram accounting (no fixed packet constraint)
    packet_grams_num INTEGER CHECK (packet_grams_num IS NULL OR typeof(packet_grams_num)='integer') CHECK (packet_grams_num IS NULL OR packet_grams_num > 0),
    packet_grams_den INTEGER CHECK (packet_grams_den IS NULL OR typeof(packet_grams_den)='integer') CHECK (packet_grams_den IS NULL OR packet_grams_den > 0),
    enforce_whole_packets INTEGER CHECK (enforce_whole_packets IS NULL OR typeof(enforce_whole_packets)='integer') NOT NULL DEFAULT 0 CHECK (enforce_whole_packets IN (0, 1)),
    is_archived INTEGER CHECK (is_archived IS NULL OR typeof(is_archived)='integer') NOT NULL DEFAULT 0 CHECK (is_archived IN (0, 1)),
    created_at_utc TEXT NOT NULL,
    UNIQUE (seed_bank_id, variety_code),
    CHECK (
        (packet_grams_num IS NULL AND packet_grams_den IS NULL AND enforce_whole_packets = 0)
        OR (packet_grams_num IS NOT NULL AND packet_grams_den IS NOT NULL)
    )
);

CREATE TABLE IF NOT EXISTS agricultural_seasons (
    season_id TEXT NOT NULL PRIMARY KEY,
    seed_bank_id TEXT NOT NULL REFERENCES seed_banks(seed_bank_id) ON DELETE RESTRICT,
    season_code TEXT NOT NULL,
    season_order INTEGER CHECK (season_order IS NULL OR typeof(season_order)='integer') NOT NULL CHECK (season_order >= 1),
    season_type TEXT NOT NULL CHECK (season_type IN (
        'SORNAVARI', 'KURUVAI', 'SAMBA', 'THALADI', 'NAVARAI', 'KHARIF', 'RABI', 'CUSTOM'
    )),
    local_start_date TEXT NOT NULL,
    local_end_date TEXT NOT NULL,
    default_return_due_date TEXT NOT NULL,
    season_status TEXT NOT NULL DEFAULT 'PLANNED' CHECK (season_status IN ('PLANNED', 'ACTIVE', 'CLOSED')),
    created_at_utc TEXT NOT NULL,
    UNIQUE (seed_bank_id, season_code),
    UNIQUE (seed_bank_id, season_order),
    CHECK (local_end_date >= local_start_date)
);

-- ============================================================================
-- 3. LOTS, QUALITY TESTS & APPEND-ONLY PHYSICAL STOCK LEDGER
-- ============================================================================

CREATE TABLE IF NOT EXISTS seed_lots (
    lot_id TEXT NOT NULL PRIMARY KEY,
    seed_bank_id TEXT NOT NULL REFERENCES seed_banks(seed_bank_id) ON DELETE RESTRICT,
    variety_id TEXT NOT NULL REFERENCES seed_varieties(variety_id) ON DELETE RESTRICT,
    lot_code TEXT NOT NULL,
    intake_date_local TEXT CHECK (intake_date_local IS NULL OR (length(intake_date_local)=10 AND date(intake_date_local,'+0 days') IS intake_date_local)) NOT NULL,
    expiry_date_local TEXT CHECK (expiry_date_local IS NULL OR (length(expiry_date_local)=10 AND date(expiry_date_local,'+0 days') IS expiry_date_local)),
    source_type TEXT NOT NULL CHECK (source_type IN (
        'OPENING_COUNT', 'EXTERNAL_RECEIPT', 'LOAN_RETURN_RECEIPT', 'REGENERATION_HARVEST'
    )),
    -- Explicit separation of hold/eligibility status from physical mass and viability proxy
    quality_test_status TEXT NOT NULL DEFAULT 'UNTESTED' CHECK (quality_test_status IN (
        'UNTESTED', 'PASSED', 'FAILED', 'STALE'
    )),
    distribution_eligibility TEXT NOT NULL DEFAULT 'HOLD_UNTESTED' CHECK (distribution_eligibility IN (
        'ELIGIBLE', 'HOLD_UNTESTED', 'QUARANTINED', 'DAMAGED', 'EXPIRED', 'CONSERVATION_ONLY'
    )),
    measurement_provenance TEXT NOT NULL CHECK (measurement_provenance IN (
        'RECORDED_MEASUREMENT', 'COORDINATOR_ESTIMATE', 'SYNTHETIC_FIXTURE'
    )),
    is_archived INTEGER CHECK (is_archived IS NULL OR typeof(is_archived)='integer') NOT NULL DEFAULT 0 CHECK (is_archived IN (0, 1)),
    created_at_utc TEXT NOT NULL,
    UNIQUE (seed_bank_id, lot_code),
    CHECK (expiry_date_local IS NULL OR expiry_date_local > intake_date_local),
    -- Hard guardrail: UNTESTED, FAILED, or STALE lots cannot be marked ELIGIBLE for distribution
    CHECK (NOT (distribution_eligibility = 'ELIGIBLE' AND quality_test_status <> 'PASSED'))
);

CREATE TABLE IF NOT EXISTS quality_tests (
    test_id TEXT NOT NULL PRIMARY KEY,
    seed_bank_id TEXT NOT NULL REFERENCES seed_banks(seed_bank_id) ON DELETE RESTRICT,
    lot_id TEXT NOT NULL REFERENCES seed_lots(lot_id) ON DELETE RESTRICT,
    test_date_local TEXT CHECK (test_date_local IS NULL OR (length(test_date_local)=10 AND date(test_date_local,'+0 days') IS test_date_local)) NOT NULL,
    test_method TEXT NOT NULL CHECK (test_method IN (
        'RAG_DOLL_CLOTH', 'SAND_TRAY', 'BLOTTING_PAPER', 'LAB_CERTIFIED', 'OTHER'
    )),
    tested_seed_count INTEGER CHECK (tested_seed_count IS NULL OR typeof(tested_seed_count)='integer') NOT NULL CHECK (tested_seed_count > 0),
    germinated_seed_count INTEGER CHECK (germinated_seed_count IS NULL OR typeof(germinated_seed_count)='integer') NOT NULL CHECK (germinated_seed_count >= 0 AND germinated_seed_count <= tested_seed_count),
    -- Measured ratio stored explicitly; never confused with physical mass
    germination_ratio REAL GENERATED ALWAYS AS (CAST(germinated_seed_count AS REAL) / tested_seed_count) STORED,
    moisture_pct REAL CHECK (moisture_pct IS NULL OR (moisture_pct >= 0.0 AND moisture_pct <= 40.0)),
    physical_purity_pct REAL CHECK (physical_purity_pct IS NULL OR (physical_purity_pct >= 0.0 AND physical_purity_pct <= 100.0)),
    pest_damage_observed INTEGER CHECK (pest_damage_observed IS NULL OR typeof(pest_damage_observed)='integer') NOT NULL DEFAULT 0 CHECK (pest_damage_observed IN (0, 1)),
    destructive_sample_grams INTEGER CHECK (destructive_sample_grams IS NULL OR typeof(destructive_sample_grams)='integer') NOT NULL DEFAULT 0 CHECK (destructive_sample_grams >= 0),
    reviewer_actor TEXT NOT NULL,
    verdict TEXT NOT NULL CHECK (verdict IN ('PASSED', 'FAILED', 'REVIEW_REQUIRED')),
    notes TEXT,
    created_at_utc TEXT NOT NULL
);

-- Single source of truth for physical seed mass (exact signed integer grams).
-- Every physical movement is recorded ONCE here; no redundant mutable balance column on seed_lots.
CREATE TABLE IF NOT EXISTS stock_movements (
    movement_id TEXT NOT NULL PRIMARY KEY,
    seed_bank_id TEXT NOT NULL REFERENCES seed_banks(seed_bank_id) ON DELETE RESTRICT,
    lot_id TEXT NOT NULL REFERENCES seed_lots(lot_id) ON DELETE RESTRICT,
    season_id TEXT REFERENCES agricultural_seasons(season_id) ON DELETE RESTRICT,
    event_kind TEXT NOT NULL CHECK (event_kind IN (
        'OPENING_BALANCE',
        'EXTERNAL_RECEIPT',
        'LOAN_RETURN_RECEIPT',
        'REGENERATION_HARVEST',
        'LOAN_ISSUE',
        'PHYSICAL_LOSS',
        'REGENERATION_WITHDRAWAL',
        'DESTRUCTIVE_TEST_SAMPLE',
        'REVERSAL_CORRECTION'
    )),
    delta_grams INTEGER CHECK (delta_grams IS NULL OR typeof(delta_grams)='integer') NOT NULL CHECK (delta_grams <> 0),
    source_event_id TEXT NOT NULL,
    line_no INTEGER CHECK (line_no IS NULL OR typeof(line_no)='integer') NOT NULL DEFAULT 1 CHECK (line_no >= 1),
    counter_entry_movement_id TEXT REFERENCES stock_movements(movement_id) ON DELETE RESTRICT,
    actor_id TEXT NOT NULL,
    event_date_local TEXT NOT NULL,
    reason_text TEXT NOT NULL CHECK (length(trim(reason_text)) >= 3),
    provenance TEXT NOT NULL CHECK (provenance IN (
        'RECORDED_MEASUREMENT', 'COORDINATOR_ESTIMATE', 'SYNTHETIC_FIXTURE'
    )),
    recorded_at_utc TEXT NOT NULL,
    -- Prevents duplicate movement posting for the same domain event + lot + line
    UNIQUE (source_event_id, lot_id, line_no),
    -- Sign invariants by event kind
    CHECK (
        (event_kind IN ('OPENING_BALANCE', 'EXTERNAL_RECEIPT', 'LOAN_RETURN_RECEIPT', 'REGENERATION_HARVEST') AND delta_grams > 0)
        OR (event_kind IN ('LOAN_ISSUE', 'PHYSICAL_LOSS', 'REGENERATION_WITHDRAWAL', 'DESTRUCTIVE_TEST_SAMPLE') AND delta_grams < 0)
        OR (event_kind = 'REVERSAL_CORRECTION' AND counter_entry_movement_id IS NOT NULL)
    )
);

-- Immutability triggers on append-only stock_movements
CREATE TRIGGER IF NOT EXISTS trg_stock_movements_no_update
BEFORE UPDATE ON stock_movements
BEGIN
    SELECT RAISE(ABORT, 'ERR_IMMUTABLE_LEDGER: stock_movements is append-only; use REVERSAL_CORRECTION');
END;

CREATE TRIGGER IF NOT EXISTS trg_stock_movements_no_delete
BEFORE DELETE ON stock_movements
BEGIN
    SELECT RAISE(ABORT, 'ERR_IMMUTABLE_LEDGER: stock_movements rows cannot be deleted');
END;

-- Non-negative lot balance invariant enforced at DB trigger level on every insert
CREATE TRIGGER IF NOT EXISTS trg_stock_movements_nonnegative_balance
AFTER INSERT ON stock_movements
BEGIN
    SELECT CASE
        WHEN (SELECT COALESCE(SUM(delta_grams), 0) FROM stock_movements WHERE lot_id = NEW.lot_id) < 0
        THEN RAISE(ABORT, 'ERR_NEGATIVE_INVENTORY: movement would drive lot physical balance below 0 grams')
    END;
END;

-- ============================================================================
-- 4. VERSIONED RESERVE POLICIES & CONSERVATION / REGENERATION
-- ============================================================================

CREATE TABLE IF NOT EXISTS reserve_policies (
    reserve_policy_id TEXT NOT NULL PRIMARY KEY,
    seed_bank_id TEXT NOT NULL REFERENCES seed_banks(seed_bank_id) ON DELETE RESTRICT,
    variety_id TEXT NOT NULL REFERENCES seed_varieties(variety_id) ON DELETE RESTRICT,
    season_id TEXT NOT NULL REFERENCES agricultural_seasons(season_id) ON DELETE RESTRICT,
    policy_version INTEGER CHECK (policy_version IS NULL OR typeof(policy_version)='integer') NOT NULL CHECK (policy_version >= 1),
    -- MVP provisional policy: fixed coordinator-approved physical grams
    policy_mode TEXT NOT NULL DEFAULT 'FIXED_GRAMS' CHECK (policy_mode IN (
        'FIXED_GRAMS', 'EXPERIMENTAL_QUANTILE', 'EXPERIMENTAL_WORST_CASE', 'EXPERIMENTAL_PERCENTAGE'
    )),
    reserve_grams INTEGER CHECK (reserve_grams IS NULL OR typeof(reserve_grams)='integer') NOT NULL CHECK (reserve_grams >= 0),
    experimental_params_json TEXT,
    rationale TEXT NOT NULL CHECK (length(trim(rationale)) >= 5),
    approved_by_actor TEXT NOT NULL,
    is_active INTEGER CHECK (is_active IS NULL OR typeof(is_active)='integer') NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at_utc TEXT NOT NULL,
    UNIQUE (seed_bank_id, variety_id, season_id, policy_version)
);

CREATE TABLE IF NOT EXISTS conservation_criteria (
    criteria_id TEXT NOT NULL PRIMARY KEY,
    seed_bank_id TEXT NOT NULL REFERENCES seed_banks(seed_bank_id) ON DELETE RESTRICT,
    variety_id TEXT NOT NULL REFERENCES seed_varieties(variety_id) ON DELETE RESTRICT,
    criteria_version INTEGER CHECK (criteria_version IS NULL OR typeof(criteria_version)='integer') NOT NULL CHECK (criteria_version >= 1),
    -- Locally reviewed per-variety thresholds (never hardcoded globally)
    low_stock_cutoff_grams INTEGER CHECK (low_stock_cutoff_grams IS NULL OR typeof(low_stock_cutoff_grams)='integer') NOT NULL CHECK (low_stock_cutoff_grams >= 0),
    min_germination_ratio REAL NOT NULL CHECK (min_germination_ratio > 0.0 AND min_germination_ratio <= 1.0),
    max_test_age_days INTEGER CHECK (max_test_age_days IS NULL OR typeof(max_test_age_days)='integer') NOT NULL CHECK (max_test_age_days > 0),
    min_representative_sample_grams INTEGER CHECK (min_representative_sample_grams IS NULL OR typeof(min_representative_sample_grams)='integer') NOT NULL CHECK (min_representative_sample_grams > 0),
    allowed_season_types_json TEXT NOT NULL,
    has_verified_backup INTEGER CHECK (has_verified_backup IS NULL OR typeof(has_verified_backup)='integer') NOT NULL DEFAULT 0 CHECK (has_verified_backup IN (0, 1)),
    plot_cost_units INTEGER CHECK (plot_cost_units IS NULL OR typeof(plot_cost_units)='integer') NOT NULL DEFAULT 1 CHECK (plot_cost_units >= 1),
    reviewed_by_actor TEXT NOT NULL,
    is_active INTEGER CHECK (is_active IS NULL OR typeof(is_active)='integer') NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at_utc TEXT NOT NULL,
    UNIQUE (seed_bank_id, variety_id, criteria_version)
);

-- Explicitly separates a regeneration reservation from actual physical withdrawal
CREATE TABLE IF NOT EXISTS regeneration_reservations (
    reservation_id TEXT NOT NULL PRIMARY KEY,
    seed_bank_id TEXT NOT NULL REFERENCES seed_banks(seed_bank_id) ON DELETE RESTRICT,
    variety_id TEXT NOT NULL REFERENCES seed_varieties(variety_id) ON DELETE RESTRICT,
    source_lot_id TEXT NOT NULL REFERENCES seed_lots(lot_id) ON DELETE RESTRICT,
    target_season_id TEXT NOT NULL REFERENCES agricultural_seasons(season_id) ON DELETE RESTRICT,
    reserved_grams INTEGER CHECK (reserved_grams IS NULL OR typeof(reserved_grams)='integer') NOT NULL CHECK (reserved_grams > 0),
    plot_cost_units INTEGER CHECK (plot_cost_units IS NULL OR typeof(plot_cost_units)='integer') NOT NULL DEFAULT 1 CHECK (plot_cost_units >= 1),
    reservation_status TEXT NOT NULL DEFAULT 'PROPOSED' CHECK (reservation_status IN (
        'PROPOSED', 'COMMITTED', 'WITHDRAWN_FOR_SOWING', 'HARVESTED', 'CANCELLED', 'FAILED'
    )),
    -- Links to the exact physical withdrawal movement once sown (prevents double-counting)
    withdrawal_movement_id TEXT UNIQUE REFERENCES stock_movements(movement_id) ON DELETE RESTRICT,
    harvest_lot_id TEXT REFERENCES seed_lots(lot_id) ON DELETE RESTRICT,
    reviewed_by_actor TEXT,
    rationale TEXT NOT NULL,
    created_at_utc TEXT NOT NULL,
    CHECK (
        (reservation_status IN ('WITHDRAWN_FOR_SOWING', 'HARVESTED') AND withdrawal_movement_id IS NOT NULL)
        OR (reservation_status IN ('PROPOSED', 'COMMITTED', 'CANCELLED', 'FAILED') AND withdrawal_movement_id IS NULL)
    )
);

-- ============================================================================
-- 5. REQUESTS, PROPOSALS, APPROVALS, LOAN COHORTS & RETURNS
-- ============================================================================

CREATE TABLE IF NOT EXISTS seed_requests (
    request_id TEXT NOT NULL PRIMARY KEY,
    seed_bank_id TEXT NOT NULL REFERENCES seed_banks(seed_bank_id) ON DELETE RESTRICT,
    season_id TEXT NOT NULL REFERENCES agricultural_seasons(season_id) ON DELETE RESTRICT,
    variety_id TEXT NOT NULL REFERENCES seed_varieties(variety_id) ON DELETE RESTRICT,
    anonymous_group_code TEXT NOT NULL CHECK (length(trim(anonymous_group_code)) >= 2),
    received_order INTEGER CHECK (received_order IS NULL OR typeof(received_order)='integer') NOT NULL CHECK (received_order >= 1),
    requested_grams INTEGER CHECK (requested_grams IS NULL OR typeof(requested_grams)='integer') NOT NULL CHECK (requested_grams > 0),
    -- Approved operational minimum (0 by default; never farmer-scored)
    approved_min_grams INTEGER CHECK (approved_min_grams IS NULL OR typeof(approved_min_grams)='integer') NOT NULL DEFAULT 0 CHECK (approved_min_grams >= 0 AND approved_min_grams <= requested_grams),
    request_date_local TEXT NOT NULL,
    request_status TEXT NOT NULL DEFAULT 'OPEN' CHECK (request_status IN (
        'OPEN', 'FULFILLED_FULL', 'FULFILLED_PARTIAL', 'DENIED_SHORTAGE', 'CANCELLED'
    )),
    created_at_utc TEXT NOT NULL,
    UNIQUE (seed_bank_id, season_id, variety_id, received_order)
);

CREATE TABLE IF NOT EXISTS operational_snapshots (
    snapshot_id TEXT NOT NULL PRIMARY KEY,
    seed_bank_id TEXT NOT NULL REFERENCES seed_banks(seed_bank_id) ON DELETE RESTRICT,
    snapshot_revision INTEGER CHECK (snapshot_revision IS NULL OR typeof(snapshot_revision)='integer') NOT NULL CHECK (snapshot_revision >= 0),
    input_digest_sha256 TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    captured_at_utc TEXT NOT NULL
);

CREATE TRIGGER IF NOT EXISTS trg_snapshots_no_update
BEFORE UPDATE ON operational_snapshots
BEGIN
    SELECT RAISE(ABORT, 'ERR_IMMUTABLE_SNAPSHOT: operational_snapshots cannot be modified');
END;

CREATE TABLE IF NOT EXISTS proposals (
    proposal_id TEXT NOT NULL PRIMARY KEY,
    seed_bank_id TEXT NOT NULL REFERENCES seed_banks(seed_bank_id) ON DELETE RESTRICT,
    season_id TEXT NOT NULL REFERENCES agricultural_seasons(season_id) ON DELETE RESTRICT,
    snapshot_id TEXT NOT NULL REFERENCES operational_snapshots(snapshot_id) ON DELETE RESTRICT,
    snapshot_revision INTEGER CHECK (snapshot_revision IS NULL OR typeof(snapshot_revision)='integer') NOT NULL,
    proposal_mode TEXT NOT NULL CHECK (proposal_mode IN ('ALLOCATION', 'REGENERATION', 'SIMULATION')),
    method_version TEXT NOT NULL,
    policy_version_ref TEXT NOT NULL,
    replay_seed INTEGER,
    solver_status TEXT NOT NULL CHECK (solver_status IN (
        'OPTIMAL', 'FEASIBLE', 'INFEASIBLE', 'NONOPTIMAL_TIMEOUT', 'SUPPRESSED_MISSING_DATA', 'ERROR'
    )),
    proposal_status TEXT NOT NULL DEFAULT 'DRAFT' CHECK (proposal_status IN (
        'DRAFT', 'APPROVED_APPLIED', 'REJECTED', 'SUPERSEDED_STALE'
    )),
    lines_json TEXT NOT NULL,
    reason_codes_json TEXT NOT NULL,
    binding_constraints_json TEXT NOT NULL,
    assumptions_json TEXT NOT NULL,
    created_by_actor TEXT NOT NULL,
    created_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS coordinator_approvals (
    approval_id TEXT NOT NULL PRIMARY KEY,
    seed_bank_id TEXT NOT NULL REFERENCES seed_banks(seed_bank_id) ON DELETE RESTRICT,
    proposal_id TEXT NOT NULL UNIQUE REFERENCES proposals(proposal_id) ON DELETE RESTRICT,
    expected_revision INTEGER CHECK (expected_revision IS NULL OR typeof(expected_revision)='integer') NOT NULL,
    committed_revision INTEGER CHECK (committed_revision IS NULL OR typeof(committed_revision)='integer') NOT NULL,
    decision TEXT NOT NULL CHECK (decision IN ('APPROVED_AS_IS', 'APPROVED_MODIFIED', 'REJECTED')),
    approved_lines_json TEXT NOT NULL,
    actor_id TEXT NOT NULL,
    actor_role TEXT NOT NULL CHECK (actor_role IN ('coordinator', 'administrator')),
    decision_reason TEXT NOT NULL CHECK (length(trim(decision_reason)) >= 3),
    decided_at_utc TEXT NOT NULL
);

-- Loan cohort accounting: immutable contractual terms separated from physical returns
CREATE TABLE IF NOT EXISTS loan_issues (
    loan_id TEXT NOT NULL PRIMARY KEY,
    seed_bank_id TEXT NOT NULL REFERENCES seed_banks(seed_bank_id) ON DELETE RESTRICT,
    season_id TEXT NOT NULL REFERENCES agricultural_seasons(season_id) ON DELETE RESTRICT,
    request_id TEXT NOT NULL REFERENCES seed_requests(request_id) ON DELETE RESTRICT,
    lot_id TEXT NOT NULL REFERENCES seed_lots(lot_id) ON DELETE RESTRICT,
    proposal_id TEXT REFERENCES proposals(proposal_id) ON DELETE RESTRICT,
    approval_id TEXT REFERENCES coordinator_approvals(approval_id) ON DELETE RESTRICT,
    issue_movement_id TEXT NOT NULL UNIQUE REFERENCES stock_movements(movement_id) ON DELETE RESTRICT,
    issued_grams INTEGER CHECK (issued_grams IS NULL OR typeof(issued_grams)='integer') NOT NULL CHECK (issued_grams > 0),
    -- Immutable bank-policy terms captured at loan issuance
    contractual_multiplier_num INTEGER CHECK (contractual_multiplier_num IS NULL OR typeof(contractual_multiplier_num)='integer') NOT NULL CHECK (contractual_multiplier_num >= 1),
    contractual_multiplier_den INTEGER CHECK (contractual_multiplier_den IS NULL OR typeof(contractual_multiplier_den)='integer') NOT NULL CHECK (contractual_multiplier_den >= 1),
    contractual_due_grams INTEGER CHECK (contractual_due_grams IS NULL OR typeof(contractual_due_grams)='integer') NOT NULL CHECK (contractual_due_grams >= issued_grams),
    due_season_id TEXT NOT NULL REFERENCES agricultural_seasons(season_id) ON DELETE RESTRICT,
    due_date_local TEXT NOT NULL,
    issue_date_local TEXT NOT NULL,
    loan_status TEXT NOT NULL DEFAULT 'OPEN' CHECK (loan_status IN (
        'OPEN', 'PARTIALLY_SETTLED', 'SETTLED', 'OVERDUE', 'WAIVED'
    )),
    waived_grams INTEGER CHECK (waived_grams IS NULL OR typeof(waived_grams)='integer') NOT NULL DEFAULT 0 CHECK (waived_grams >= 0 AND waived_grams <= contractual_due_grams),
    waiver_reason TEXT,
    created_at_utc TEXT NOT NULL,
    CHECK (due_date_local > issue_date_local),
    CHECK (loan_status <> 'WAIVED' OR (waiver_reason IS NOT NULL AND length(trim(waiver_reason)) >= 5))
);

-- Return receipts link a loan issue to a newly created incoming physical lot
CREATE TABLE IF NOT EXISTS return_receipts (
    receipt_id TEXT NOT NULL PRIMARY KEY,
    seed_bank_id TEXT NOT NULL REFERENCES seed_banks(seed_bank_id) ON DELETE RESTRICT,
    loan_id TEXT NOT NULL REFERENCES loan_issues(loan_id) ON DELETE RESTRICT,
    incoming_lot_id TEXT NOT NULL REFERENCES seed_lots(lot_id) ON DELETE RESTRICT,
    receipt_movement_id TEXT NOT NULL UNIQUE REFERENCES stock_movements(movement_id) ON DELETE RESTRICT,
    return_date_local TEXT NOT NULL,
    received_grams INTEGER CHECK (received_grams IS NULL OR typeof(received_grams)='integer') NOT NULL CHECK (received_grams > 0),
    applied_to_contract_grams INTEGER CHECK (applied_to_contract_grams IS NULL OR typeof(applied_to_contract_grams)='integer') NOT NULL CHECK (applied_to_contract_grams >= 0 AND applied_to_contract_grams <= received_grams),
    excess_grams INTEGER CHECK (excess_grams IS NULL OR typeof(excess_grams)='integer') NOT NULL CHECK (excess_grams >= 0 AND applied_to_contract_grams + excess_grams = received_grams),
    condition_status TEXT NOT NULL CHECK (condition_status IN (
        'ACCEPTED_PENDING_TEST', 'QUARANTINED', 'REJECTED_DAMAGED'
    )),
    is_late INTEGER CHECK (is_late IS NULL OR typeof(is_late)='integer') NOT NULL DEFAULT 0 CHECK (is_late IN (0, 1)),
    notes TEXT,
    created_at_utc TEXT NOT NULL
);

-- ============================================================================
-- 6. IDEMPOTENCY (WITH PAYLOAD HASH) & APPEND-ONLY AUDIT LOG
-- ============================================================================

CREATE TABLE IF NOT EXISTS idempotency_records (
    client_id TEXT NOT NULL,
    operation_name TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    payload_sha256 TEXT NOT NULL,
    response_status_code INTEGER CHECK (response_status_code IS NULL OR typeof(response_status_code)='integer') NOT NULL,
    response_body_json TEXT NOT NULL,
    created_at_utc TEXT NOT NULL,
    PRIMARY KEY (client_id, operation_name, idempotency_key)
);

CREATE TABLE IF NOT EXISTS audit_events (
    audit_id TEXT NOT NULL PRIMARY KEY,
    seed_bank_id TEXT NOT NULL REFERENCES seed_banks(seed_bank_id) ON DELETE RESTRICT,
    event_timestamp_utc TEXT NOT NULL,
    actor_id TEXT NOT NULL,
    actor_role TEXT NOT NULL CHECK (actor_role IN ('viewer', 'coordinator', 'administrator', 'system')),
    action_type TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    before_revision INTEGER CHECK (before_revision IS NULL OR typeof(before_revision)='integer') NOT NULL,
    after_revision INTEGER CHECK (after_revision IS NULL OR typeof(after_revision)='integer') NOT NULL,
    details_json TEXT NOT NULL,
    -- Tamper-detection digest (protects against accidental corruption; NOT a defense against privileged OS attacker)
    prev_event_hash TEXT NOT NULL,
    event_hash TEXT NOT NULL
);

CREATE TRIGGER IF NOT EXISTS trg_audit_events_no_update
BEFORE UPDATE ON audit_events
BEGIN
    SELECT RAISE(ABORT, 'ERR_IMMUTABLE_AUDIT: audit_events is append-only');
END;

CREATE TRIGGER IF NOT EXISTS trg_audit_events_no_delete
BEFORE DELETE ON audit_events
BEGIN
    SELECT RAISE(ABORT, 'ERR_IMMUTABLE_AUDIT: audit_events cannot be deleted');
END;

-- ============================================================================
-- 7. READ VIEWS (DERIVED PHYSICAL BALANCE, VIABILITY PROXY & ELIGIBLE MASS)
-- ============================================================================

-- Physical balance per lot derived solely from append-only stock_movements
CREATE VIEW IF NOT EXISTS v_lot_physical_balances AS
SELECT
    l.lot_id,
    l.seed_bank_id,
    l.variety_id,
    l.lot_code,
    l.quality_test_status,
    l.distribution_eligibility,
    l.expiry_date_local,
    COALESCE(SUM(m.delta_grams), 0) AS physical_mass_grams,
    COALESCE((
        SELECT SUM(r.reserved_grams)
        FROM regeneration_reservations r
        WHERE r.source_lot_id = l.lot_id
          AND r.reservation_status = 'COMMITTED'
    ), 0) AS committed_regen_reserved_grams,
    MAX(0, COALESCE((SELECT SUM(r.reserved_grams) FROM regeneration_reservations r WHERE r.source_lot_id=l.lot_id AND r.reservation_status='COMMITTED'),0)-COALESCE(SUM(m.delta_grams),0)) AS physical_commitment_deficit_grams,
    -- Allocatable eligible mass excludes non-ELIGIBLE lots and committed regeneration reservations
    CASE
        WHEN l.distribution_eligibility = 'ELIGIBLE' AND l.quality_test_status = 'PASSED'
        AND l.intake_date_local <= vg_as_of() AND (l.expiry_date_local IS NULL OR l.expiry_date_local > vg_as_of())
        AND EXISTS (SELECT 1 FROM quality_tests t JOIN conservation_criteria c ON c.variety_id=l.variety_id AND c.is_active=1
          WHERE t.test_id=(SELECT q.test_id FROM quality_tests q WHERE q.lot_id=l.lot_id
          AND q.test_date_local BETWEEN l.intake_date_local AND vg_as_of()
          ORDER BY q.test_date_local DESC,q.created_at_utc DESC,q.test_id DESC LIMIT 1) AND t.verdict='PASSED'
          AND t.germination_ratio>=c.min_germination_ratio
          AND julianday(vg_as_of())-julianday(t.test_date_local) BETWEEN 0 AND c.max_test_age_days)
        AND EXISTS (SELECT 1 FROM seed_varieties v WHERE v.variety_id=l.variety_id AND v.is_archived=0)
        THEN MAX(0, COALESCE(SUM(m.delta_grams), 0) - COALESCE((
            SELECT SUM(r.reserved_grams)
            FROM regeneration_reservations r
            WHERE r.source_lot_id = l.lot_id
              AND r.reservation_status = 'COMMITTED'
        ), 0))
        ELSE 0
    END AS eligible_unreserved_grams
FROM seed_lots l
LEFT JOIN stock_movements m ON m.lot_id = l.lot_id
WHERE l.is_archived = 0
GROUP BY l.lot_id;

-- Separate view for estimated viability proxy (never substituted for eligible physical mass)
CREATE VIEW IF NOT EXISTS v_lot_viability_proxy AS
SELECT
    b.lot_id,
    b.variety_id,
    b.physical_mass_grams,
    b.eligible_unreserved_grams,
    qt.test_date_local AS latest_test_date_local,
    qt.germination_ratio AS latest_germination_ratio,
    CASE
        WHEN qt.germination_ratio IS NOT NULL
        THEN CAST(b.physical_mass_grams * qt.germination_ratio AS INTEGER)
        ELSE NULL
    END AS estimated_viable_mass_proxy_grams
FROM v_lot_physical_balances b
LEFT JOIN quality_tests qt ON qt.test_id = (
    SELECT q2.test_id
    FROM quality_tests q2
    WHERE q2.lot_id = b.lot_id
    AND q2.test_date_local <= vg_as_of()
    ORDER BY q2.test_date_local DESC, q2.created_at_utc DESC,q2.test_id DESC
    LIMIT 1
);

CREATE TRIGGER guard_schema_migrations_6 BEFORE UPDATE ON schema_migrations
WHEN OLD.version IS NOT NEW.version
BEGIN SELECT RAISE(ABORT,'immutable identity'); END;

CREATE TRIGGER guard_schema_migrations_7 BEFORE INSERT ON schema_migrations
WHEN EXISTS(SELECT 1 FROM schema_migrations WHERE version=NEW.version)
BEGIN SELECT RAISE(ABORT,'duplicate identity'); END;

CREATE TRIGGER guard_seed_banks_8 BEFORE UPDATE ON seed_banks
WHEN OLD.seed_bank_id IS NOT NEW.seed_bank_id
BEGIN SELECT RAISE(ABORT,'immutable identity'); END;

CREATE TRIGGER guard_seed_banks_9 BEFORE INSERT ON seed_banks
WHEN EXISTS(SELECT 1 FROM seed_banks WHERE seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'duplicate identity'); END;

CREATE TRIGGER guard_bank_policies_10 BEFORE UPDATE ON bank_policies
WHEN OLD.policy_id IS NOT NEW.policy_id OR OLD.seed_bank_id IS NOT NEW.seed_bank_id
BEGIN SELECT RAISE(ABORT,'immutable identity'); END;

CREATE TRIGGER guard_bank_policies_11 BEFORE INSERT ON bank_policies
WHEN EXISTS(SELECT 1 FROM bank_policies WHERE policy_id=NEW.policy_id)
BEGIN SELECT RAISE(ABORT,'duplicate identity'); END;

CREATE TRIGGER guard_seed_varieties_12 BEFORE UPDATE ON seed_varieties
WHEN OLD.variety_id IS NOT NEW.variety_id OR OLD.seed_bank_id IS NOT NEW.seed_bank_id
BEGIN SELECT RAISE(ABORT,'immutable identity'); END;

CREATE TRIGGER guard_seed_varieties_13 BEFORE INSERT ON seed_varieties
WHEN EXISTS(SELECT 1 FROM seed_varieties WHERE variety_id=NEW.variety_id)
BEGIN SELECT RAISE(ABORT,'duplicate identity'); END;

CREATE TRIGGER guard_agricultural_seasons_14 BEFORE UPDATE ON agricultural_seasons
WHEN OLD.season_id IS NOT NEW.season_id OR OLD.seed_bank_id IS NOT NEW.seed_bank_id
BEGIN SELECT RAISE(ABORT,'immutable identity'); END;

CREATE TRIGGER guard_agricultural_seasons_15 BEFORE INSERT ON agricultural_seasons
WHEN EXISTS(SELECT 1 FROM agricultural_seasons WHERE season_id=NEW.season_id)
BEGIN SELECT RAISE(ABORT,'duplicate identity'); END;

CREATE TRIGGER guard_seed_lots_16 BEFORE UPDATE ON seed_lots
WHEN OLD.lot_id IS NOT NEW.lot_id OR OLD.seed_bank_id IS NOT NEW.seed_bank_id OR OLD.variety_id IS NOT NEW.variety_id
BEGIN SELECT RAISE(ABORT,'immutable identity'); END;

CREATE TRIGGER guard_seed_lots_17 BEFORE INSERT ON seed_lots
WHEN NEW.variety_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM seed_varieties p WHERE p.variety_id=NEW.variety_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_seed_lots_18 BEFORE UPDATE ON seed_lots
WHEN NEW.variety_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM seed_varieties p WHERE p.variety_id=NEW.variety_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_seed_lots_19 BEFORE INSERT ON seed_lots
WHEN EXISTS(SELECT 1 FROM seed_lots WHERE lot_id=NEW.lot_id)
BEGIN SELECT RAISE(ABORT,'duplicate identity'); END;

CREATE TRIGGER guard_quality_tests_20 BEFORE UPDATE ON quality_tests
WHEN OLD.test_id IS NOT NEW.test_id OR OLD.seed_bank_id IS NOT NEW.seed_bank_id OR OLD.lot_id IS NOT NEW.lot_id
BEGIN SELECT RAISE(ABORT,'immutable identity'); END;

CREATE TRIGGER guard_quality_tests_21 BEFORE INSERT ON quality_tests
WHEN NEW.lot_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM seed_lots p WHERE p.lot_id=NEW.lot_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_quality_tests_22 BEFORE UPDATE ON quality_tests
WHEN NEW.lot_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM seed_lots p WHERE p.lot_id=NEW.lot_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_quality_tests_23 BEFORE INSERT ON quality_tests
WHEN EXISTS(SELECT 1 FROM quality_tests WHERE test_id=NEW.test_id)
BEGIN SELECT RAISE(ABORT,'duplicate identity'); END;

CREATE TRIGGER guard_stock_movements_24 BEFORE INSERT ON stock_movements
WHEN NEW.lot_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM seed_lots p WHERE p.lot_id=NEW.lot_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_stock_movements_25 BEFORE UPDATE ON stock_movements
WHEN NEW.lot_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM seed_lots p WHERE p.lot_id=NEW.lot_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_stock_movements_26 BEFORE INSERT ON stock_movements
WHEN NEW.season_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM agricultural_seasons p WHERE p.season_id=NEW.season_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_stock_movements_27 BEFORE UPDATE ON stock_movements
WHEN NEW.season_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM agricultural_seasons p WHERE p.season_id=NEW.season_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_stock_movements_28 BEFORE INSERT ON stock_movements
WHEN NEW.counter_entry_movement_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM stock_movements p WHERE p.movement_id=NEW.counter_entry_movement_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_stock_movements_29 BEFORE UPDATE ON stock_movements
WHEN NEW.counter_entry_movement_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM stock_movements p WHERE p.movement_id=NEW.counter_entry_movement_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_stock_movements_30 BEFORE INSERT ON stock_movements
WHEN EXISTS(SELECT 1 FROM stock_movements WHERE movement_id=NEW.movement_id)
BEGIN SELECT RAISE(ABORT,'duplicate identity'); END;

CREATE TRIGGER guard_reserve_policies_31 BEFORE UPDATE ON reserve_policies
WHEN OLD.reserve_policy_id IS NOT NEW.reserve_policy_id OR OLD.seed_bank_id IS NOT NEW.seed_bank_id OR OLD.variety_id IS NOT NEW.variety_id OR OLD.season_id IS NOT NEW.season_id
BEGIN SELECT RAISE(ABORT,'immutable identity'); END;

CREATE TRIGGER guard_reserve_policies_32 BEFORE INSERT ON reserve_policies
WHEN NEW.variety_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM seed_varieties p WHERE p.variety_id=NEW.variety_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_reserve_policies_33 BEFORE UPDATE ON reserve_policies
WHEN NEW.variety_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM seed_varieties p WHERE p.variety_id=NEW.variety_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_reserve_policies_34 BEFORE INSERT ON reserve_policies
WHEN NEW.season_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM agricultural_seasons p WHERE p.season_id=NEW.season_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_reserve_policies_35 BEFORE UPDATE ON reserve_policies
WHEN NEW.season_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM agricultural_seasons p WHERE p.season_id=NEW.season_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_reserve_policies_36 BEFORE INSERT ON reserve_policies
WHEN EXISTS(SELECT 1 FROM reserve_policies WHERE reserve_policy_id=NEW.reserve_policy_id)
BEGIN SELECT RAISE(ABORT,'duplicate identity'); END;

CREATE TRIGGER guard_conservation_criteria_37 BEFORE UPDATE ON conservation_criteria
WHEN OLD.criteria_id IS NOT NEW.criteria_id OR OLD.seed_bank_id IS NOT NEW.seed_bank_id OR OLD.variety_id IS NOT NEW.variety_id
BEGIN SELECT RAISE(ABORT,'immutable identity'); END;

CREATE TRIGGER guard_conservation_criteria_38 BEFORE INSERT ON conservation_criteria
WHEN NEW.variety_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM seed_varieties p WHERE p.variety_id=NEW.variety_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_conservation_criteria_39 BEFORE UPDATE ON conservation_criteria
WHEN NEW.variety_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM seed_varieties p WHERE p.variety_id=NEW.variety_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_conservation_criteria_40 BEFORE INSERT ON conservation_criteria
WHEN EXISTS(SELECT 1 FROM conservation_criteria WHERE criteria_id=NEW.criteria_id)
BEGIN SELECT RAISE(ABORT,'duplicate identity'); END;

CREATE TRIGGER guard_regeneration_reservations_41 BEFORE UPDATE ON regeneration_reservations
WHEN OLD.reservation_id IS NOT NEW.reservation_id OR OLD.seed_bank_id IS NOT NEW.seed_bank_id OR OLD.variety_id IS NOT NEW.variety_id OR OLD.source_lot_id IS NOT NEW.source_lot_id OR OLD.target_season_id IS NOT NEW.target_season_id
BEGIN SELECT RAISE(ABORT,'immutable identity'); END;

CREATE TRIGGER guard_regeneration_reservations_42 BEFORE INSERT ON regeneration_reservations
WHEN NEW.variety_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM seed_varieties p WHERE p.variety_id=NEW.variety_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_regeneration_reservations_43 BEFORE UPDATE ON regeneration_reservations
WHEN NEW.variety_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM seed_varieties p WHERE p.variety_id=NEW.variety_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_regeneration_reservations_44 BEFORE INSERT ON regeneration_reservations
WHEN NEW.source_lot_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM seed_lots p WHERE p.lot_id=NEW.source_lot_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_regeneration_reservations_45 BEFORE UPDATE ON regeneration_reservations
WHEN NEW.source_lot_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM seed_lots p WHERE p.lot_id=NEW.source_lot_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_regeneration_reservations_46 BEFORE INSERT ON regeneration_reservations
WHEN NEW.target_season_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM agricultural_seasons p WHERE p.season_id=NEW.target_season_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_regeneration_reservations_47 BEFORE UPDATE ON regeneration_reservations
WHEN NEW.target_season_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM agricultural_seasons p WHERE p.season_id=NEW.target_season_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_regeneration_reservations_48 BEFORE INSERT ON regeneration_reservations
WHEN NEW.withdrawal_movement_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM stock_movements p WHERE p.movement_id=NEW.withdrawal_movement_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_regeneration_reservations_49 BEFORE UPDATE ON regeneration_reservations
WHEN NEW.withdrawal_movement_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM stock_movements p WHERE p.movement_id=NEW.withdrawal_movement_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_regeneration_reservations_50 BEFORE INSERT ON regeneration_reservations
WHEN NEW.harvest_lot_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM seed_lots p WHERE p.lot_id=NEW.harvest_lot_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_regeneration_reservations_51 BEFORE UPDATE ON regeneration_reservations
WHEN NEW.harvest_lot_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM seed_lots p WHERE p.lot_id=NEW.harvest_lot_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_regeneration_reservations_52 BEFORE INSERT ON regeneration_reservations
WHEN EXISTS(SELECT 1 FROM regeneration_reservations WHERE reservation_id=NEW.reservation_id)
BEGIN SELECT RAISE(ABORT,'duplicate identity'); END;

CREATE TRIGGER guard_seed_requests_53 BEFORE UPDATE ON seed_requests
WHEN OLD.request_id IS NOT NEW.request_id OR OLD.seed_bank_id IS NOT NEW.seed_bank_id OR OLD.season_id IS NOT NEW.season_id OR OLD.variety_id IS NOT NEW.variety_id
BEGIN SELECT RAISE(ABORT,'immutable identity'); END;

CREATE TRIGGER guard_seed_requests_54 BEFORE INSERT ON seed_requests
WHEN NEW.season_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM agricultural_seasons p WHERE p.season_id=NEW.season_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_seed_requests_55 BEFORE UPDATE ON seed_requests
WHEN NEW.season_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM agricultural_seasons p WHERE p.season_id=NEW.season_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_seed_requests_56 BEFORE INSERT ON seed_requests
WHEN NEW.variety_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM seed_varieties p WHERE p.variety_id=NEW.variety_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_seed_requests_57 BEFORE UPDATE ON seed_requests
WHEN NEW.variety_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM seed_varieties p WHERE p.variety_id=NEW.variety_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_seed_requests_58 BEFORE INSERT ON seed_requests
WHEN EXISTS(SELECT 1 FROM seed_requests WHERE request_id=NEW.request_id)
BEGIN SELECT RAISE(ABORT,'duplicate identity'); END;

CREATE TRIGGER guard_operational_snapshots_59 BEFORE INSERT ON operational_snapshots
WHEN EXISTS(SELECT 1 FROM operational_snapshots WHERE snapshot_id=NEW.snapshot_id)
BEGIN SELECT RAISE(ABORT,'duplicate identity'); END;

CREATE TRIGGER guard_proposals_60 BEFORE UPDATE ON proposals
WHEN OLD.proposal_id IS NOT NEW.proposal_id OR OLD.seed_bank_id IS NOT NEW.seed_bank_id OR OLD.season_id IS NOT NEW.season_id OR OLD.snapshot_id IS NOT NEW.snapshot_id
BEGIN SELECT RAISE(ABORT,'immutable identity'); END;

CREATE TRIGGER guard_proposals_61 BEFORE INSERT ON proposals
WHEN NEW.season_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM agricultural_seasons p WHERE p.season_id=NEW.season_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_proposals_62 BEFORE UPDATE ON proposals
WHEN NEW.season_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM agricultural_seasons p WHERE p.season_id=NEW.season_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_proposals_63 BEFORE INSERT ON proposals
WHEN NEW.snapshot_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM operational_snapshots p WHERE p.snapshot_id=NEW.snapshot_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_proposals_64 BEFORE UPDATE ON proposals
WHEN NEW.snapshot_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM operational_snapshots p WHERE p.snapshot_id=NEW.snapshot_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_proposals_65 BEFORE INSERT ON proposals
WHEN EXISTS(SELECT 1 FROM proposals WHERE proposal_id=NEW.proposal_id)
BEGIN SELECT RAISE(ABORT,'duplicate identity'); END;

CREATE TRIGGER guard_coordinator_approvals_66 BEFORE UPDATE ON coordinator_approvals
WHEN OLD.approval_id IS NOT NEW.approval_id OR OLD.seed_bank_id IS NOT NEW.seed_bank_id OR OLD.proposal_id IS NOT NEW.proposal_id
BEGIN SELECT RAISE(ABORT,'immutable identity'); END;

CREATE TRIGGER guard_coordinator_approvals_67 BEFORE INSERT ON coordinator_approvals
WHEN NEW.proposal_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM proposals p WHERE p.proposal_id=NEW.proposal_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_coordinator_approvals_68 BEFORE UPDATE ON coordinator_approvals
WHEN NEW.proposal_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM proposals p WHERE p.proposal_id=NEW.proposal_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_coordinator_approvals_69 BEFORE INSERT ON coordinator_approvals
WHEN EXISTS(SELECT 1 FROM coordinator_approvals WHERE approval_id=NEW.approval_id)
BEGIN SELECT RAISE(ABORT,'duplicate identity'); END;

CREATE TRIGGER guard_loan_issues_70 BEFORE UPDATE ON loan_issues
WHEN OLD.loan_id IS NOT NEW.loan_id OR OLD.seed_bank_id IS NOT NEW.seed_bank_id OR OLD.season_id IS NOT NEW.season_id OR OLD.request_id IS NOT NEW.request_id OR OLD.lot_id IS NOT NEW.lot_id OR OLD.proposal_id IS NOT NEW.proposal_id OR OLD.approval_id IS NOT NEW.approval_id OR OLD.issue_movement_id IS NOT NEW.issue_movement_id OR OLD.due_season_id IS NOT NEW.due_season_id
BEGIN SELECT RAISE(ABORT,'immutable identity'); END;

CREATE TRIGGER guard_loan_issues_71 BEFORE INSERT ON loan_issues
WHEN NEW.season_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM agricultural_seasons p WHERE p.season_id=NEW.season_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_loan_issues_72 BEFORE UPDATE ON loan_issues
WHEN NEW.season_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM agricultural_seasons p WHERE p.season_id=NEW.season_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_loan_issues_73 BEFORE INSERT ON loan_issues
WHEN NEW.request_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM seed_requests p WHERE p.request_id=NEW.request_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_loan_issues_74 BEFORE UPDATE ON loan_issues
WHEN NEW.request_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM seed_requests p WHERE p.request_id=NEW.request_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_loan_issues_75 BEFORE INSERT ON loan_issues
WHEN NEW.lot_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM seed_lots p WHERE p.lot_id=NEW.lot_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_loan_issues_76 BEFORE UPDATE ON loan_issues
WHEN NEW.lot_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM seed_lots p WHERE p.lot_id=NEW.lot_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_loan_issues_77 BEFORE INSERT ON loan_issues
WHEN NEW.proposal_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM proposals p WHERE p.proposal_id=NEW.proposal_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_loan_issues_78 BEFORE UPDATE ON loan_issues
WHEN NEW.proposal_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM proposals p WHERE p.proposal_id=NEW.proposal_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_loan_issues_79 BEFORE INSERT ON loan_issues
WHEN NEW.approval_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM coordinator_approvals p WHERE p.approval_id=NEW.approval_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_loan_issues_80 BEFORE UPDATE ON loan_issues
WHEN NEW.approval_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM coordinator_approvals p WHERE p.approval_id=NEW.approval_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_loan_issues_81 BEFORE INSERT ON loan_issues
WHEN NEW.issue_movement_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM stock_movements p WHERE p.movement_id=NEW.issue_movement_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_loan_issues_82 BEFORE UPDATE ON loan_issues
WHEN NEW.issue_movement_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM stock_movements p WHERE p.movement_id=NEW.issue_movement_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_loan_issues_83 BEFORE INSERT ON loan_issues
WHEN NEW.due_season_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM agricultural_seasons p WHERE p.season_id=NEW.due_season_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_loan_issues_84 BEFORE UPDATE ON loan_issues
WHEN NEW.due_season_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM agricultural_seasons p WHERE p.season_id=NEW.due_season_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_loan_issues_85 BEFORE INSERT ON loan_issues
WHEN EXISTS(SELECT 1 FROM loan_issues WHERE loan_id=NEW.loan_id)
BEGIN SELECT RAISE(ABORT,'duplicate identity'); END;

CREATE TRIGGER guard_return_receipts_86 BEFORE UPDATE ON return_receipts
WHEN OLD.receipt_id IS NOT NEW.receipt_id OR OLD.seed_bank_id IS NOT NEW.seed_bank_id OR OLD.loan_id IS NOT NEW.loan_id OR OLD.incoming_lot_id IS NOT NEW.incoming_lot_id OR OLD.receipt_movement_id IS NOT NEW.receipt_movement_id
BEGIN SELECT RAISE(ABORT,'immutable identity'); END;

CREATE TRIGGER guard_return_receipts_87 BEFORE INSERT ON return_receipts
WHEN NEW.loan_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM loan_issues p WHERE p.loan_id=NEW.loan_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_return_receipts_88 BEFORE UPDATE ON return_receipts
WHEN NEW.loan_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM loan_issues p WHERE p.loan_id=NEW.loan_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_return_receipts_89 BEFORE INSERT ON return_receipts
WHEN NEW.incoming_lot_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM seed_lots p WHERE p.lot_id=NEW.incoming_lot_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_return_receipts_90 BEFORE UPDATE ON return_receipts
WHEN NEW.incoming_lot_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM seed_lots p WHERE p.lot_id=NEW.incoming_lot_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_return_receipts_91 BEFORE INSERT ON return_receipts
WHEN NEW.receipt_movement_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM stock_movements p WHERE p.movement_id=NEW.receipt_movement_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_return_receipts_92 BEFORE UPDATE ON return_receipts
WHEN NEW.receipt_movement_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM stock_movements p WHERE p.movement_id=NEW.receipt_movement_id AND p.seed_bank_id=NEW.seed_bank_id)
BEGIN SELECT RAISE(ABORT,'bank mismatch'); END;

CREATE TRIGGER guard_return_receipts_93 BEFORE INSERT ON return_receipts
WHEN EXISTS(SELECT 1 FROM return_receipts WHERE receipt_id=NEW.receipt_id)
BEGIN SELECT RAISE(ABORT,'duplicate identity'); END;

CREATE TRIGGER guard_audit_events_94 BEFORE INSERT ON audit_events
WHEN EXISTS(SELECT 1 FROM audit_events WHERE audit_id=NEW.audit_id)
BEGIN SELECT RAISE(ABORT,'duplicate identity'); END;

CREATE TRIGGER guard_db_metadata_95 BEFORE UPDATE ON db_metadata
WHEN 1
BEGIN SELECT RAISE(ABORT,'immutable database identity'); END;

CREATE TRIGGER guard_db_metadata_96 BEFORE DELETE ON db_metadata
WHEN 1
BEGIN SELECT RAISE(ABORT,'immutable database identity'); END;

CREATE TRIGGER guard_db_metadata_97 BEFORE INSERT ON db_metadata
WHEN EXISTS(SELECT 1 FROM db_metadata)
BEGIN SELECT RAISE(ABORT,'mode already initialized'); END;

CREATE TRIGGER guard_stock_movements_98 BEFORE INSERT ON stock_movements
WHEN NOT EXISTS(SELECT 1 FROM db_metadata WHERE (db_mode='SYNTHETIC_ISOLATED')=(NEW.provenance='SYNTHETIC_FIXTURE'))
BEGIN SELECT RAISE(ABORT,'database provenance mismatch'); END;

CREATE TRIGGER guard_stock_movements_99 BEFORE UPDATE ON stock_movements
WHEN NOT EXISTS(SELECT 1 FROM db_metadata WHERE (db_mode='SYNTHETIC_ISOLATED')=(NEW.provenance='SYNTHETIC_FIXTURE'))
BEGIN SELECT RAISE(ABORT,'database provenance mismatch'); END;

CREATE TRIGGER guard_seed_lots_100 BEFORE INSERT ON seed_lots
WHEN NOT EXISTS(SELECT 1 FROM db_metadata WHERE (db_mode='SYNTHETIC_ISOLATED')=(NEW.measurement_provenance='SYNTHETIC_FIXTURE'))
BEGIN SELECT RAISE(ABORT,'database provenance mismatch'); END;

CREATE TRIGGER guard_seed_lots_101 BEFORE UPDATE ON seed_lots
WHEN NOT EXISTS(SELECT 1 FROM db_metadata WHERE (db_mode='SYNTHETIC_ISOLATED')=(NEW.measurement_provenance='SYNTHETIC_FIXTURE'))
BEGIN SELECT RAISE(ABORT,'database provenance mismatch'); END;

CREATE TRIGGER guard_stock_movements_102 BEFORE INSERT ON stock_movements
WHEN (NEW.event_kind<>'REVERSAL_CORRECTION' AND NEW.counter_entry_movement_id IS NOT NULL)
 OR (NEW.event_kind='REVERSAL_CORRECTION' AND NOT EXISTS(
 SELECT 1 FROM stock_movements o WHERE o.movement_id=NEW.counter_entry_movement_id AND o.event_kind<>'REVERSAL_CORRECTION'
 AND o.lot_id=NEW.lot_id AND o.season_id IS NEW.season_id AND o.seed_bank_id=NEW.seed_bank_id
 AND o.event_date_local<=NEW.event_date_local AND (NEW.delta_grams>0)<>(o.delta_grams>0)
 AND abs(NEW.delta_grams)<=abs(o.delta_grams)-COALESCE((SELECT sum(abs(delta_grams)) FROM stock_movements WHERE counter_entry_movement_id=o.movement_id),0)))
BEGIN SELECT RAISE(ABORT,'invalid reversal'); END;

CREATE UNIQUE INDEX one_correction_event ON stock_movements(source_event_id,counter_entry_movement_id) WHERE event_kind='REVERSAL_CORRECTION';
CREATE UNIQUE INDEX one_active_quality_policy ON conservation_criteria(variety_id) WHERE is_active=1;
CREATE UNIQUE INDEX one_active_floor ON reserve_policies(variety_id,season_id) WHERE is_active=1;

CREATE TRIGGER guard_seed_varieties_103 BEFORE INSERT ON seed_varieties
WHEN NEW.enforce_whole_packets=1 AND NEW.packet_grams_num % NEW.packet_grams_den <> 0
BEGIN SELECT RAISE(ABORT,'fractional gram packet'); END;

CREATE TRIGGER guard_seed_varieties_104 BEFORE UPDATE ON seed_varieties
WHEN NEW.enforce_whole_packets=1 AND NEW.packet_grams_num % NEW.packet_grams_den <> 0
BEGIN SELECT RAISE(ABORT,'fractional gram packet'); END;

CREATE TRIGGER guard_regeneration_reservations_105 BEFORE INSERT ON regeneration_reservations
WHEN NOT EXISTS(SELECT 1 FROM seed_lots WHERE lot_id=NEW.source_lot_id AND variety_id=NEW.variety_id)
 OR (NEW.harvest_lot_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM seed_lots WHERE lot_id=NEW.harvest_lot_id AND variety_id=NEW.variety_id AND source_type='REGENERATION_HARVEST'))
 OR (NEW.withdrawal_movement_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM stock_movements WHERE movement_id=NEW.withdrawal_movement_id AND lot_id=NEW.source_lot_id AND season_id=NEW.target_season_id AND source_event_id=NEW.reservation_id AND event_kind='REGENERATION_WITHDRAWAL' AND delta_grams=-NEW.reserved_grams))
BEGIN SELECT RAISE(ABORT,'reservation link mismatch'); END;

CREATE TRIGGER guard_regeneration_reservations_106 BEFORE UPDATE ON regeneration_reservations
WHEN NOT EXISTS(SELECT 1 FROM seed_lots WHERE lot_id=NEW.source_lot_id AND variety_id=NEW.variety_id)
 OR (NEW.harvest_lot_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM seed_lots WHERE lot_id=NEW.harvest_lot_id AND variety_id=NEW.variety_id AND source_type='REGENERATION_HARVEST'))
 OR (NEW.withdrawal_movement_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM stock_movements WHERE movement_id=NEW.withdrawal_movement_id AND lot_id=NEW.source_lot_id AND season_id=NEW.target_season_id AND source_event_id=NEW.reservation_id AND event_kind='REGENERATION_WITHDRAWAL' AND delta_grams=-NEW.reserved_grams))
BEGIN SELECT RAISE(ABORT,'reservation link mismatch'); END;

CREATE TRIGGER guard_regeneration_reservations_107 BEFORE INSERT ON regeneration_reservations
WHEN NEW.reservation_status='COMMITTED' AND (NEW.reserved_grams)>0 AND (
 (NEW.reserved_grams)>coalesce((SELECT eligible_unreserved_grams FROM v_lot_physical_balances WHERE lot_id=NEW.source_lot_id),0)
 OR NOT EXISTS(SELECT 1 FROM reserve_policies rp WHERE rp.variety_id=NEW.variety_id AND rp.season_id=NEW.target_season_id AND rp.is_active=1 AND rp.policy_mode='FIXED_GRAMS'
 AND (NEW.reserved_grams) <= (SELECT coalesce(sum(eligible_unreserved_grams),0) FROM v_lot_physical_balances WHERE variety_id=NEW.variety_id)-rp.reserve_grams))
BEGIN SELECT RAISE(ABORT,'insufficient eligible unreserved stock or floor unavailable'); END;

CREATE TRIGGER guard_regeneration_reservations_108 BEFORE UPDATE ON regeneration_reservations
WHEN NEW.reservation_status='COMMITTED' AND (NEW.reserved_grams-(CASE WHEN OLD.reservation_status='COMMITTED' THEN OLD.reserved_grams ELSE 0 END))>0 AND (
 (NEW.reserved_grams-(CASE WHEN OLD.reservation_status='COMMITTED' THEN OLD.reserved_grams ELSE 0 END))>coalesce((SELECT eligible_unreserved_grams FROM v_lot_physical_balances WHERE lot_id=NEW.source_lot_id),0)
 OR NOT EXISTS(SELECT 1 FROM reserve_policies rp WHERE rp.variety_id=NEW.variety_id AND rp.season_id=NEW.target_season_id AND rp.is_active=1 AND rp.policy_mode='FIXED_GRAMS'
 AND (NEW.reserved_grams-(CASE WHEN OLD.reservation_status='COMMITTED' THEN OLD.reserved_grams ELSE 0 END)) <= (SELECT coalesce(sum(eligible_unreserved_grams),0) FROM v_lot_physical_balances WHERE variety_id=NEW.variety_id)-rp.reserve_grams))
BEGIN SELECT RAISE(ABORT,'insufficient eligible unreserved stock or floor unavailable'); END;

CREATE TRIGGER guard_regeneration_reservations_109 BEFORE UPDATE ON regeneration_reservations
WHEN OLD.reservation_status IN ('WITHDRAWN_FOR_SOWING','HARVESTED','CANCELLED','FAILED')
 AND NOT(OLD.reservation_status='WITHDRAWN_FOR_SOWING' AND NEW.reservation_status IN ('HARVESTED','FAILED') AND NEW.reserved_grams=OLD.reserved_grams)
BEGIN SELECT RAISE(ABORT,'closed reservation'); END;

CREATE TRIGGER guard_regeneration_reservations_110 BEFORE DELETE ON regeneration_reservations
WHEN OLD.reservation_status<>'PROPOSED'
BEGIN SELECT RAISE(ABORT,'preserve reservation history'); END;

CREATE TRIGGER guard_loan_issues_111 BEFORE UPDATE ON loan_issues
WHEN NEW.issued_grams IS NOT OLD.issued_grams OR NEW.contractual_multiplier_num IS NOT OLD.contractual_multiplier_num OR NEW.contractual_multiplier_den IS NOT OLD.contractual_multiplier_den OR NEW.contractual_due_grams IS NOT OLD.contractual_due_grams OR NEW.due_date_local IS NOT OLD.due_date_local OR NEW.issue_date_local IS NOT OLD.issue_date_local
BEGIN SELECT RAISE(ABORT,'immutable contractual terms'); END;

CREATE TRIGGER guard_loan_issues_112 BEFORE DELETE ON loan_issues
WHEN 1
BEGIN SELECT RAISE(ABORT,'preserve loan'); END;

CREATE TRIGGER guard_return_receipts_113 BEFORE UPDATE ON return_receipts
WHEN 1
BEGIN SELECT RAISE(ABORT,'immutable receipt'); END;

CREATE TRIGGER guard_return_receipts_114 BEFORE DELETE ON return_receipts
WHEN 1
BEGIN SELECT RAISE(ABORT,'immutable receipt'); END;

CREATE TRIGGER guard_loan_issues_115 BEFORE INSERT ON loan_issues
WHEN NOT EXISTS(SELECT 1 FROM seed_requests r JOIN seed_lots l ON r.variety_id=l.variety_id
 JOIN stock_movements m ON m.lot_id=l.lot_id WHERE r.request_id=NEW.request_id AND r.season_id=NEW.season_id AND l.lot_id=NEW.lot_id
 AND m.movement_id=NEW.issue_movement_id AND m.source_event_id=NEW.loan_id AND m.season_id=NEW.season_id AND m.event_kind='LOAN_ISSUE' AND m.delta_grams=-NEW.issued_grams AND m.event_date_local=NEW.issue_date_local)
 OR (NEW.proposal_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM proposals WHERE proposal_id=NEW.proposal_id AND season_id=NEW.season_id))
 OR (NEW.approval_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM coordinator_approvals WHERE approval_id=NEW.approval_id AND proposal_id=NEW.proposal_id AND decision<>'REJECTED'))
 OR NEW.waived_grams>NEW.contractual_due_grams-coalesce((SELECT sum(applied_to_contract_grams) FROM return_receipts WHERE loan_id=NEW.loan_id),0)
BEGIN SELECT RAISE(ABORT,'loan linkage or settlement mismatch'); END;

CREATE TRIGGER guard_loan_issues_116 BEFORE UPDATE ON loan_issues
WHEN NOT EXISTS(SELECT 1 FROM seed_requests r JOIN seed_lots l ON r.variety_id=l.variety_id
 JOIN stock_movements m ON m.lot_id=l.lot_id WHERE r.request_id=NEW.request_id AND r.season_id=NEW.season_id AND l.lot_id=NEW.lot_id
 AND m.movement_id=NEW.issue_movement_id AND m.source_event_id=NEW.loan_id AND m.season_id=NEW.season_id AND m.event_kind='LOAN_ISSUE' AND m.delta_grams=-NEW.issued_grams AND m.event_date_local=NEW.issue_date_local)
 OR (NEW.proposal_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM proposals WHERE proposal_id=NEW.proposal_id AND season_id=NEW.season_id))
 OR (NEW.approval_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM coordinator_approvals WHERE approval_id=NEW.approval_id AND proposal_id=NEW.proposal_id AND decision<>'REJECTED'))
 OR NEW.waived_grams>NEW.contractual_due_grams-coalesce((SELECT sum(applied_to_contract_grams) FROM return_receipts WHERE loan_id=NEW.loan_id),0)
BEGIN SELECT RAISE(ABORT,'loan linkage or settlement mismatch'); END;

CREATE TRIGGER guard_loan_issues_117 BEFORE INSERT ON loan_issues
WHEN NEW.issued_grams>(SELECT requested_grams FROM seed_requests WHERE request_id=NEW.request_id)-coalesce((SELECT sum(issued_grams) FROM loan_issues WHERE request_id=NEW.request_id),0)
BEGIN SELECT RAISE(ABORT,'request over-issued'); END;

CREATE TRIGGER guard_return_receipts_118 BEFORE INSERT ON return_receipts
WHEN NOT EXISTS(SELECT 1 FROM loan_issues a JOIN seed_lots oldlot ON oldlot.lot_id=a.lot_id
 JOIN seed_lots incoming ON incoming.variety_id=oldlot.variety_id AND incoming.source_type='LOAN_RETURN_RECEIPT'
 JOIN stock_movements m ON m.lot_id=incoming.lot_id WHERE a.loan_id=NEW.loan_id AND incoming.lot_id=NEW.incoming_lot_id AND m.movement_id=NEW.receipt_movement_id
 AND m.event_kind='LOAN_RETURN_RECEIPT' AND m.source_event_id=NEW.receipt_id AND m.delta_grams=NEW.received_grams AND m.event_date_local=NEW.return_date_local AND NEW.return_date_local>=a.issue_date_local
 AND NEW.applied_to_contract_grams<=a.contractual_due_grams-a.waived_grams-coalesce((SELECT sum(applied_to_contract_grams) FROM return_receipts WHERE loan_id=a.loan_id),0))
BEGIN SELECT RAISE(ABORT,'return linkage or outstanding balance mismatch'); END;

-- Enable on every connection, alongside foreign_keys. Covers deletes implicit in REPLACE.
PRAGMA recursive_triggers=ON;
CREATE TRIGGER immutable_variety_business_key BEFORE UPDATE OF variety_code ON seed_varieties
WHEN NEW.variety_code<>OLD.variety_code BEGIN SELECT RAISE(ABORT,'immutable variety code'); END;
CREATE TRIGGER request_quantity_guard BEFORE UPDATE OF requested_grams ON seed_requests
WHEN NEW.requested_grams<(SELECT coalesce(sum(issued_grams),0) FROM loan_issues WHERE request_id=OLD.request_id)
BEGIN SELECT RAISE(ABORT,'request below issued mass'); END;
CREATE TRIGGER reversal_identity_guard BEFORE INSERT ON stock_movements
WHEN NEW.event_kind='REVERSAL_CORRECTION' AND (
 NEW.source_event_id=(SELECT source_event_id FROM stock_movements WHERE movement_id=NEW.counter_entry_movement_id)
 OR trim(NEW.source_event_id)='' OR trim(NEW.movement_id)='')
BEGIN SELECT RAISE(ABORT,'distinct correction event required'); END;
CREATE TRIGGER immutable_mode_delete BEFORE DELETE ON db_metadata
BEGIN SELECT RAISE(ABORT,'immutable database identity'); END;
CREATE TRIGGER issue_capacity_guard BEFORE INSERT ON stock_movements
WHEN NEW.event_kind='LOAN_ISSUE' AND NOT EXISTS (
 SELECT 1 FROM v_lot_physical_balances b JOIN reserve_policies p
 ON p.variety_id=b.variety_id AND p.season_id=NEW.season_id AND p.is_active=1 AND p.policy_mode='FIXED_GRAMS'
 WHERE b.lot_id=NEW.lot_id AND b.eligible_unreserved_grams>=-NEW.delta_grams AND
 (SELECT sum(eligible_unreserved_grams) FROM v_lot_physical_balances WHERE variety_id=b.variety_id)-p.reserve_grams>=-NEW.delta_grams)
BEGIN SELECT RAISE(ABORT,'issue exceeds eligible capacity'); END;
CREATE UNIQUE INDEX unique_sowing ON stock_movements(source_event_id) WHERE event_kind='REGENERATION_WITHDRAWAL';
CREATE TRIGGER sowing_guard BEFORE INSERT ON stock_movements
WHEN NEW.event_kind='REGENERATION_WITHDRAWAL' AND NOT EXISTS (
 SELECT 1 FROM regeneration_reservations r WHERE r.reservation_id=NEW.source_event_id AND r.source_lot_id=NEW.lot_id
 AND r.target_season_id=NEW.season_id AND r.reservation_status='COMMITTED' AND r.reserved_grams=-NEW.delta_grams)
BEGIN SELECT RAISE(ABORT,'withdrawal requires matching commitment'); END;
CREATE TRIGGER freeze_withdrawal_link BEFORE UPDATE ON regeneration_reservations
WHEN OLD.withdrawal_movement_id IS NOT NULL AND (OLD.withdrawal_movement_id IS NOT NEW.withdrawal_movement_id OR OLD.reserved_grams<>NEW.reserved_grams)
BEGIN SELECT RAISE(ABORT,'withdrawal link immutable'); END;
CREATE TRIGGER due_terms_guard BEFORE INSERT ON loan_issues
WHEN typeof(NEW.issued_grams*NEW.contractual_multiplier_num)<>'integer'
 OR (NEW.issued_grams*NEW.contractual_multiplier_num)%NEW.contractual_multiplier_den<>0
 OR (NEW.issued_grams*NEW.contractual_multiplier_num)/NEW.contractual_multiplier_den<>NEW.contractual_due_grams
BEGIN SELECT RAISE(ABORT,'contract requires exact representable due grams'); END;
CREATE TRIGGER sow_loss_guard BEFORE INSERT ON stock_movements
WHEN NEW.event_kind='REGENERATION_WITHDRAWAL' AND NOT EXISTS(
 SELECT 1 FROM v_lot_physical_balances b JOIN reserve_policies p
 ON p.variety_id=b.variety_id AND p.season_id=NEW.season_id AND p.is_active=1 AND p.policy_mode='FIXED_GRAMS'
 JOIN seed_lots l ON l.lot_id=b.lot_id
 JOIN conservation_criteria c ON c.variety_id=b.variety_id AND c.is_active=1
 JOIN quality_tests t ON t.test_id=(SELECT test_id FROM quality_tests WHERE lot_id=b.lot_id AND test_date_local BETWEEN l.intake_date_local AND vg_as_of() ORDER BY test_date_local DESC,created_at_utc DESC,test_id DESC LIMIT 1)
 WHERE b.lot_id=NEW.lot_id AND b.physical_mass_grams>=b.committed_regen_reserved_grams
 AND l.distribution_eligibility='ELIGIBLE' AND l.quality_test_status='PASSED' AND t.verdict='PASSED'
 AND t.germination_ratio>=c.min_germination_ratio AND julianday(vg_as_of())-julianday(t.test_date_local)<=c.max_test_age_days
 AND (l.expiry_date_local IS NULL OR l.expiry_date_local>vg_as_of())
 AND EXISTS(SELECT 1 FROM seed_varieties v WHERE v.variety_id=b.variety_id AND v.is_archived=0)
 AND (SELECT sum(eligible_unreserved_grams) FROM v_lot_physical_balances WHERE variety_id=b.variety_id)>=p.reserve_grams)
BEGIN SELECT RAISE(ABORT,'review commitments after loss or quality change'); END;
