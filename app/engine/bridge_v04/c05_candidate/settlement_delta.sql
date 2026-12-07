-- Disposable synthetic C05 experiment only. Not an approved migration.
-- The legacy return_receipts table is preserved but new entries are prohibited in this experiment.
CREATE TABLE lab_return_intakes(
  intake_id TEXT NOT NULL PRIMARY KEY,
  seed_bank_id TEXT NOT NULL REFERENCES seed_banks(seed_bank_id),
  loan_id TEXT NOT NULL REFERENCES loan_issues(loan_id),
  incoming_lot_id TEXT NOT NULL UNIQUE REFERENCES seed_lots(lot_id),
  receipt_movement_id TEXT NOT NULL UNIQUE REFERENCES stock_movements(movement_id),
  received_grams INTEGER NOT NULL CHECK(typeof(received_grams)='integer' AND received_grams>0),
  received_date_local TEXT NOT NULL CHECK(date(received_date_local,'+0 days') IS received_date_local AND length(received_date_local)=10),
  actor_id TEXT NOT NULL,
  created_at_utc TEXT NOT NULL
);
CREATE TRIGGER lab_intake_validate BEFORE INSERT ON lab_return_intakes
WHEN NOT EXISTS(
 SELECT 1 FROM db_metadata WHERE db_mode='SYNTHETIC_ISOLATED')
 OR NOT EXISTS(
 SELECT 1 FROM loan_issues a JOIN seed_lots src ON src.lot_id=a.lot_id
 JOIN seed_lots incoming ON incoming.lot_id=NEW.incoming_lot_id AND incoming.variety_id=src.variety_id
 JOIN stock_movements m ON m.movement_id=NEW.receipt_movement_id
 WHERE a.loan_id=NEW.loan_id AND a.seed_bank_id=NEW.seed_bank_id AND incoming.seed_bank_id=NEW.seed_bank_id
 AND incoming.source_type='LOAN_RETURN_RECEIPT' AND incoming.quality_test_status='UNTESTED'
 AND incoming.distribution_eligibility IN ('QUARANTINED','HOLD_UNTESTED') AND incoming.measurement_provenance='SYNTHETIC_FIXTURE'
 AND incoming.intake_date_local=NEW.received_date_local AND NEW.received_date_local>=a.issue_date_local
 AND m.seed_bank_id=NEW.seed_bank_id AND m.lot_id=incoming.lot_id AND m.event_kind='LOAN_RETURN_RECEIPT'
 AND m.source_event_id=NEW.intake_id AND m.delta_grams=NEW.received_grams AND m.event_date_local=NEW.received_date_local
 AND (SELECT count(*) FROM stock_movements WHERE lot_id=incoming.lot_id)=1
 AND NOT EXISTS(SELECT 1 FROM quality_tests WHERE lot_id=incoming.lot_id))
BEGIN SELECT RAISE(ABORT,'invalid synthetic return intake'); END;
CREATE TRIGGER lab_intake_update BEFORE UPDATE ON lab_return_intakes BEGIN SELECT RAISE(ABORT,'immutable intake'); END;
CREATE TRIGGER lab_intake_delete BEFORE DELETE ON lab_return_intakes BEGIN SELECT RAISE(ABORT,'preserve intake'); END;
CREATE TRIGGER lab_legacy_receipt_insert BEFORE INSERT ON return_receipts BEGIN SELECT RAISE(ABORT,'legacy receipt path disabled in candidate'); END;
-- One final whole-lot disposition. Partial acceptance requires distinct physical intake lots.
CREATE TABLE lab_return_decisions(
  decision_id TEXT NOT NULL PRIMARY KEY,
  intake_id TEXT NOT NULL UNIQUE REFERENCES lab_return_intakes(intake_id),
  quality_test_id TEXT NOT NULL REFERENCES quality_tests(test_id),
  disposition TEXT NOT NULL CHECK(disposition IN ('ACCEPTED','REJECTED')),
  accepted_grams INTEGER NOT NULL CHECK(typeof(accepted_grams)='integer' AND accepted_grams>=0),
  credited_grams INTEGER NOT NULL CHECK(typeof(credited_grams)='integer' AND credited_grams>=0),
  excess_grams INTEGER NOT NULL CHECK(typeof(excess_grams)='integer' AND excess_grams>=0),
  rejected_grams INTEGER NOT NULL CHECK(typeof(rejected_grams)='integer' AND rejected_grams>=0),
  decision_date_local TEXT NOT NULL CHECK(date(decision_date_local,'+0 days') IS decision_date_local AND length(decision_date_local)=10),
  actor_id TEXT NOT NULL,
  rationale TEXT NOT NULL CHECK(length(trim(rationale))>=3),
  created_at_utc TEXT NOT NULL,
  CHECK(credited_grams+excess_grams=accepted_grams),
  CHECK((disposition='ACCEPTED' AND accepted_grams>0 AND rejected_grams=0) OR
        (disposition='REJECTED' AND accepted_grams=0 AND credited_grams=0 AND excess_grams=0 AND rejected_grams>0))
);
CREATE VIEW lab_loan_balances AS
SELECT a.loan_id,a.seed_bank_id,a.contractual_due_grams,a.waived_grams,
 coalesce((SELECT sum(d.credited_grams) FROM lab_return_decisions d JOIN lab_return_intakes i ON i.intake_id=d.intake_id WHERE i.loan_id=a.loan_id),0) AS credited_grams,
 a.contractual_due_grams-a.waived_grams-coalesce((SELECT sum(d.credited_grams) FROM lab_return_decisions d JOIN lab_return_intakes i ON i.intake_id=d.intake_id WHERE i.loan_id=a.loan_id),0) AS outstanding_grams,
 coalesce((SELECT sum(i.received_grams) FROM lab_return_intakes i WHERE i.loan_id=a.loan_id AND NOT EXISTS(SELECT 1 FROM lab_return_decisions d WHERE d.intake_id=i.intake_id)),0) AS pending_received_grams
FROM loan_issues a;
CREATE TRIGGER lab_decision_validate BEFORE INSERT ON lab_return_decisions
WHEN NOT EXISTS(
 SELECT 1 FROM lab_return_intakes i JOIN lab_loan_balances b ON b.loan_id=i.loan_id
 JOIN seed_lots l ON l.lot_id=i.incoming_lot_id
 JOIN quality_tests t ON t.test_id=NEW.quality_test_id AND t.lot_id=l.lot_id
 JOIN conservation_criteria c ON c.variety_id=l.variety_id AND c.is_active=1
 WHERE i.intake_id=NEW.intake_id AND NEW.decision_date_local>=i.received_date_local
 AND NEW.decision_date_local=vg_as_of()
 AND t.test_date_local BETWEEN i.received_date_local AND NEW.decision_date_local
 AND t.test_id=(SELECT q.test_id FROM quality_tests q WHERE q.lot_id=l.lot_id AND q.test_date_local<=NEW.decision_date_local ORDER BY q.test_date_local DESC,q.created_at_utc DESC,q.test_id DESC LIMIT 1)
 AND l.distribution_eligibility IN ('QUARANTINED','HOLD_UNTESTED')
 AND (SELECT sum(delta_grams) FROM stock_movements WHERE lot_id=l.lot_id)=i.received_grams
 AND NEW.accepted_grams+NEW.rejected_grams=i.received_grams
 AND (
   (NEW.disposition='ACCEPTED' AND t.verdict='PASSED' AND t.germination_ratio>=c.min_germination_ratio
    AND julianday(NEW.decision_date_local)-julianday(t.test_date_local) BETWEEN 0 AND c.max_test_age_days
    AND NEW.credited_grams=min(i.received_grams,b.outstanding_grams)
    AND (NEW.excess_grams=0 OR EXISTS(SELECT 1 FROM bank_policies p WHERE p.seed_bank_id=i.seed_bank_id AND p.is_active=1 AND p.allow_excess_return=1 AND p.effective_from_date<=NEW.decision_date_local)))
   OR (NEW.disposition='REJECTED' AND t.verdict='FAILED')
 )
)
BEGIN SELECT RAISE(ABORT,'return decision violates quality or debt constraint'); END;
CREATE TRIGGER lab_decision_update BEFORE UPDATE ON lab_return_decisions BEGIN SELECT RAISE(ABORT,'immutable return decision'); END;
CREATE TRIGGER lab_decision_delete BEFORE DELETE ON lab_return_decisions BEGIN SELECT RAISE(ABORT,'preserve return decision'); END;
CREATE TRIGGER lab_waiver_cap BEFORE UPDATE OF waived_grams ON loan_issues
WHEN NEW.waived_grams>NEW.contractual_due_grams-(SELECT credited_grams FROM lab_loan_balances WHERE loan_id=NEW.loan_id)
BEGIN SELECT RAISE(ABORT,'waiver exceeds residual after quality credit'); END;
-- Keep physical intake held until separate, explicitly approved release policy exists.
CREATE TRIGGER lab_intake_no_release BEFORE UPDATE OF distribution_eligibility ON seed_lots
WHEN NEW.distribution_eligibility='ELIGIBLE' AND EXISTS(SELECT 1 FROM lab_return_intakes WHERE incoming_lot_id=NEW.lot_id)
BEGIN SELECT RAISE(ABORT,'candidate keeps return stock held; release policy pending'); END;
