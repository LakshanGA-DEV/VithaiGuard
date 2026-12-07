"""Isolated synthetic verification for Workstream 1:
- IA-07 (C05 Quality-Accepted Seed Repayment): physical intake -> quarantine (0 g credit) -> partial/full acceptance -> credit + excess -> idempotency -> audit chain.
- IA-08 (B-PART Cumulative Partial Allocation): initial partial issue -> restock -> cumulative max-min preview & atomic additional issuance -> never exceeds original demand.
Also verifies ordinary /v1/returns remains fail-closed (422) and experimental routes require opt-in header (403 without).
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from backend.app import create_app  # noqa: E402


def make_coord(db_path: Path):
    app = create_app(
        db_path=db_path,
        seed_synthetic=True,
        allow_testserver=True,
        coordinator_credential="coord-pin",
        admin_credential="admin-pass",
    )
    c = TestClient(app)
    csrf = c.post("/v1/auth/exchange", json={"launcherToken": app.state.vg["security"].launcher_token}).json()["csrfToken"]
    assert c.post("/v1/auth/unlock", json={"role": "coordinator", "credential": "coord-pin"}, headers={"X-VG-CSRF": csrf}).status_code == 200
    return app, c, csrf


def run_all() -> dict:
    checks = []

    with tempfile.TemporaryDirectory() as tmp:
        # --- IA-07 (C05) Isolated Synthetic Experiment ---
        db7 = Path(tmp) / "c05.sqlite3"
        _, c7, csrf7 = make_coord(db7)
        snap = c7.get("/v1/snapshot").json()
        # Issue initial loans via M2
        d = c7.post("/v1/planning/allocation/draft", json={}, headers={"X-VG-CSRF": csrf7}).json()
        assert c7.post(
            f"/v1/planning/allocation/{d['proposalId']}/approve",
            json={"expectedRevision": snap["bank"]["global_revision"]},
            headers={"X-VG-CSRF": csrf7, "Idempotency-Key": "c05-init-loan"},
        ).status_code == 200
        loan = c7.get("/v1/loans").json()["loans"][0]
        loan_id = loan["loan_id"]
        due_g = loan["contractual_due_grams"]

        # Ordinary /v1/returns stays fail-closed (422)
        assert c7.post("/v1/returns", json={"loanId": loan_id, "returnedGrams": 1000}, headers={"X-VG-CSRF": csrf7}).status_code == 422
        # Missing opt-in header rejected (403)
        assert c7.post(
            "/v1/experimental/c05/intake",
            json={"loanId": loan_id, "receivedGrams": 3000, "intakeDateLocal": "2026-12-03"},
            headers={"X-VG-CSRF": csrf7, "Idempotency-Key": "k-nohdr"},
        ).status_code == 403

        h_c05 = {"X-VG-CSRF": csrf7, "X-VG-EXPERIMENTAL-POLICY": "C05-SYNTHETIC-ONLY", "Idempotency-Key": "c05-in-1"}
        r_in = c7.post("/v1/experimental/c05/intake", json={"loanId": loan_id, "receivedGrams": due_g + 1000, "intakeDateLocal": "2026-12-03", "reason": "Harvest return"}, headers=h_c05)
        assert r_in.status_code == 201, r_in.text
        in_body = r_in.json()
        # Physical receipt credited 0 g while quarantined & pending != excess
        assert in_body["creditedGrams"] == 0 and in_body["pendingGrams"] == due_g + 1000 and in_body["excessAcceptedGrams"] == 0

        # Idempotent replay returns exact same intake
        r_in_rep = c7.post("/v1/experimental/c05/intake", json={"loanId": loan_id, "receivedGrams": due_g + 1000, "intakeDateLocal": "2026-12-03", "reason": "Harvest return"}, headers=h_c05)
        assert r_in_rep.json()["intakeId"] == in_body["intakeId"]

        # Partial acceptance: 500 g rejected, (due_g + 500) g accepted -> due_g credited, 500 g excess, 0 g remaining obligation
        h_st = {"X-VG-CSRF": csrf7, "X-VG-EXPERIMENTAL-POLICY": "C05-SYNTHETIC-ONLY", "Idempotency-Key": "c05-st-1"}
        # Post actual valid dated linked quality_tests record on incomingLotId (P07)
        r_qt = c7.post(
            "/v1/tests",
            json={
                "lotId": in_body["incomingLotId"],
                "testDateLocal": "2026-12-03",
                "testMethod": "RAG_DOLL_CLOTH",
                "testedSeedCount": 100,
                "germinatedSeedCount": 90,
                "destructiveSampleGrams": 0,
                "notes": "C05 return quality verification",
            },
            headers={"X-VG-CSRF": csrf7, "Idempotency-Key": "c05-qt-pass-1"},
        )
        assert r_qt.status_code == 201, r_qt.text
        r_st = c7.post(
            f"/v1/experimental/c05/intakes/{in_body['intakeId']}/resolve",
            json={"acceptedGrams": due_g + 500, "rejectedGrams": 500, "reason": "Partial quality pass"},
            headers=h_st,
        )
        assert r_st.status_code == 200, r_st.text
        st_body = r_st.json()
        assert st_body["intakeStatus"] == "ACCEPTED_PARTIAL"
        assert st_body["creditedToContractGrams"] == due_g
        assert st_body["excessAcceptedGrams"] == 500
        assert st_body["outstandingObligationGrams"] == 0
        assert st_body["loanStatus"] == "SETTLED"

        # Audit chain intact
        ver_c05 = c7.get("/v1/audit/verify").json()
        assert ver_c05["auditChain"]["valid"] is True and ver_c05["consistent"] is True and ver_c05["errorCount"] == 0, ver_c05
        checks.append({
            "id": "EXP_IA07_C05_QUALITY_ACCEPTED_REPAYMENT",
            "status": "PASS",
            "policyStatus": "ISOLATED_SYNTHETIC_EXPERIMENT_ONLY",
            "detail": f"Quarantined intake ({due_g+1000} g) credited 0 g until quality pass; partial acceptance ({due_g+500} g accepted, 500 g rejected) credited {due_g} g, recorded 500 g excess, settled loan to 0 g, preserved audit chain; ordinary /v1/returns remains fail-closed 422.",
        })

        # --- IA-08 (B-PART) Isolated Synthetic Experiment ---
        db8 = Path(tmp) / "bpart.sqlite3"
        _, c8, csrf8 = make_coord(db8)
        snap8 = c8.get("/v1/snapshot").json()
        # Initial M2 allocation partially fulfills requests (6000 g & 3000 g demands vs 6000 g surplus -> 4000 g & 2000 g)
        d8 = c8.post("/v1/planning/allocation/draft", json={}, headers={"X-VG-CSRF": csrf8}).json()
        assert c8.post(
            f"/v1/planning/allocation/{d8['proposalId']}/approve",
            json={"expectedRevision": snap8["bank"]["global_revision"]},
            headers={"X-VG-CSRF": csrf8, "Idempotency-Key": "bp-init"},
        ).status_code == 200

        # Add fresh eligible stock (new lot + passing quality test) so cumulative second round can issue remaining demand
        r_rec = c8.post(
            "/v1/receipts",
            json={"varietyId": "var-1", "lotCode": "LOT-RESTOCK", "intakeDateLocal": "2026-12-03", "grams": 4000, "seasonId": "sea-1", "sourceType": "EXTERNAL_RECEIPT"},
            headers={"X-VG-CSRF": csrf8},
        )
        assert r_rec.status_code == 201, r_rec.text
        new_lot_id = r_rec.json()["lotId"]
        assert c8.post(
            "/v1/tests",
            json={"lotId": new_lot_id, "testDateLocal": "2026-12-03", "testedSeedCount": 100, "germinatedSeedCount": 92, "destructiveSampleGrams": 0},
            headers={"X-VG-CSRF": csrf8},
        ).status_code == 201

        h_bp = {"X-VG-CSRF": csrf8, "X-VG-EXPERIMENTAL-POLICY": "B-PART-SYNTHETIC-ONLY", "Idempotency-Key": "bp-apply-1"}
        r_prev = c8.post("/v1/experimental/b-part/preview", json={"seasonId": "sea-1", "varietyId": "var-1"}, headers=h_bp)
        assert r_prev.status_code == 200, r_prev.text
        prev = r_prev.json()
        assert prev["solution"]["newIssueGrams"] == 3000  # Remaining demand across req-a (2000) + req-b (1000)
        for ln in prev["solution"]["lines"]:
            assert ln["cumulativeIssuedGrams"] <= ln["originalDemandGrams"]

        r_app = c8.post(
            "/v1/experimental/b-part/apply",
            json={"seasonId": "sea-1", "varietyId": "var-1", "expectedRevision": prev["baseRevision"]},
            headers=h_bp,
        )
        assert r_app.status_code == 200, r_app.text
        assert r_app.json()["applied"] is True
        assert c8.get("/v1/audit/verify").json()["consistent"] is True
        checks.append({
            "id": "EXP_IA08_BPART_CUMULATIVE_PARTIAL_ALLOCATION",
            "status": "PASS",
            "policyStatus": "ISOLATED_SYNTHETIC_EXPERIMENT_ONLY",
            "detail": "Reused Bridge v0.4 partial_candidate.solve() over previously issued loans + 4,000 g restock; issued exact 3,000 g remaining demand with cumulative fairness ratio 1.0, never exceeding original demand, passing full ledger consistency.",
        })

    out = {"summary": {"PASS": len(checks), "FAIL": 0}, "note": "Isolated synthetic experiments only; original IA-07 and IA-08 journeys remain BLOCKED pending Project Lead approval of C05 and B-PART.", "checks": checks}
    (ROOT / "evidence" / "EXPERIMENTAL_IA07_IA08_RESULTS.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))
    return out


if __name__ == "__main__":
    run_all()
