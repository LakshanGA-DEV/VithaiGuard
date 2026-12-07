# C05 quality-accepted settlement experiment (unapproved)

## Why this is necessary

In the original Neon v0.2.1 schema, `return_receipts` partitions receipt grams into applied-to-contract and excess, requires their sum equal the physical receipt, and disallows updates. For an unresolved 5 kg quarantined receipt, 0 kg has been accepted/credited and 0 kg is known excess. The original constraints reject that row. Setting excess to 5 kg makes the row insertable, but mislabels pending quantity and cannot later be changed. `test_01_original_cannot_encode_pending_without_false_excess` reproduces the issue against the original DDL.

## Candidate behavior

- Physical intake writes one held lot, one positive movement, one immutable intake event atomically. Debt unchanged; pending is derived separately.
- Final whole-lot quality disposition references the latest dated quality test. Acceptance requires current passed evidence and local criterion. Accepted grams are credited only up to outstanding obligation; only the accepted remainder is excess, and only if policy permits it. Rejection credits zero. A separate immutable decision event, not a second physical receipt, records the outcome.
- Candidate keeps physical seed held; credit does not establish release eligibility. Pending stock is never allocated. This makes clear that contractual settlement and physical eligibility are different concerns.
- Revision, idempotency, rollback, foreign key checks, audit records and waiver cap tested. No alteration to the original schema file. Candidate runs only in disposable in-memory synthetic fixtures, refuses existing legacy receipt history and blocks baseline bridge usage on candidate DB.

## Deliberate limitations before production

Whole-lot decisions only; split physical lots for separate assessment require approved workflow. The candidate rejects any mass change between intake and decision, including loss/destructive sampling; this avoids choosing who bears post-receipt losses without coordinator policy. Actual sample/rejection disposal, accepted-lot release, re-assessment/reversal, overdue/pending-status representation, waivers and historical migration remain review requirements. The candidate is a proof of representability and accounting, not a full return module. Production integration requires explicit C05 decision, transaction/service/HTTP design and regression testing. The existing IA-07 fixture expects receipt-time debt settlement; it is not silently rewritten.
