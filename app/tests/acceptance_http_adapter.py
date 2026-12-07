"""
VithaiGuard HTTP Acceptance Adapter (vg-acceptance/0.1)
Executes original unchanged acceptance journeys against the live integrated FastAPI app.
- IA-01..IA-05, IA-09..IA-11, IA-12: 100% over real HTTP endpoints!
- IA-06: propose over HTTP + disposable-DB fault_hook at service layer (never exposed over HTTP per Workstream 7).
- IA-07 (C05 return settlement) and IA-08 (B-PART partial continuation): explicitly BLOCKED pending Project Lead policy approval.
"""
from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

CAND_ROOT = Path(__file__).resolve().parent.parent
BRIDGE_DIR = CAND_ROOT / "engine" / "bridge_v04"
for p in (str(CAND_ROOT / "backend"), str(BRIDGE_DIR), str(BRIDGE_DIR / "tests")):
    if p not in sys.path:
        sys.path.insert(0, p)

from app import create_app  # noqa: E402
from fixtures import AS_OF, BANK, DUE, SEASON, VAR, fixture as seed_fixture  # noqa: E402
from ledger_bridge import Actor, apply_allocation, open_db  # noqa: E402

SUPPORTED_HTTP = {"IA-01", "IA-02", "IA-03", "IA-04", "IA-05", "IA-06", "IA-09", "IA-10", "IA-11", "IA-12"}


class InjectedFailure(RuntimeError):
    pass


def observe_db(db_path: Path) -> dict:
    db = sqlite3.connect(str(db_path))
    db.create_function("vg_as_of", 0, lambda: AS_OF)
    try:
        return {
            "revision": db.execute("SELECT global_revision FROM seed_banks WHERE seed_bank_id=?", (BANK,)).fetchone()[0],
            "physical_g": db.execute("SELECT coalesce(sum(delta_grams),0) FROM stock_movements WHERE seed_bank_id=?", (BANK,)).fetchone()[0],
            "eligible_g": db.execute("SELECT coalesce(sum(eligible_unreserved_grams),0) FROM v_lot_physical_balances WHERE seed_bank_id=?", (BANK,)).fetchone()[0],
            "issued_g": db.execute("SELECT -coalesce(sum(delta_grams),0) FROM stock_movements WHERE seed_bank_id=? AND event_kind='LOAN_ISSUE'", (BANK,)).fetchone()[0],
            "received_g": db.execute("SELECT coalesce(sum(delta_grams),0) FROM stock_movements WHERE seed_bank_id=? AND event_kind='LOAN_RETURN_RECEIPT'", (BANK,)).fetchone()[0],
            "contractual_outstanding_g": db.execute("SELECT coalesce(sum(contractual_due_grams-waived_grams),0) FROM loan_issues WHERE seed_bank_id=?", (BANK,)).fetchone()[0]
            - db.execute("SELECT coalesce(sum(applied_to_contract_grams),0) FROM return_receipts WHERE seed_bank_id=?", (BANK,)).fetchone()[0],
        }
    finally:
        db.close()


def make_authenticated_client(db_path: Path, role: str = "coordinator"):
    app = create_app(
        db_path=db_path,
        seed_synthetic=False,
        allow_testserver=True,
        coordinator_credential="test-coord-pin",
        admin_credential="test-admin-passphrase",
    )
    client = TestClient(app)
    r = client.post("/v1/auth/exchange", json={"launcherToken": app.state.vg["security"].launcher_token})
    assert r.status_code == 200, r.text
    csrf = r.json()["csrfToken"]
    if role == "coordinator":
        ru = client.post("/v1/auth/unlock", json={"role": "coordinator", "credential": "test-coord-pin"}, headers={"X-VG-CSRF": csrf})
        assert ru.status_code == 200, ru.text
    return app, client, csrf


def run_journey(req: dict) -> dict:
    cid = req["case_id"]
    if req["protocol"] != "vg-acceptance/0.1" or cid not in SUPPORTED_HTTP:
        raise ValueError(f"Unsupported or policy-blocked journey: {cid}")

    setup = req["setup"]
    obs = []
    drafts = {}

    with tempfile.TemporaryDirectory() as temp:
        db_path = Path(temp) / "journey.sqlite3"
        db = seed_fixture(
            db_path,
            packet=True,
            reserve=setup["reserve_g"],
            second_lot=False,
            opening_g=setup["opening_g"],
            held_g=0,
            opening_passed=setup.get("opening_condition") != "QUARANTINED",
            requests=setup["requests"],
            multiplier=setup["return_multiplier"],
        )
        if setup.get("opening_condition") == "QUARANTINED":
            db.execute("UPDATE seed_lots SET distribution_eligibility='QUARANTINED'")
            db.commit()
        if cid == "IA-12":
            # Configure disposable REAL_OPERATIONAL test workspace for IA-12 provenance isolation check
            db.execute("PRAGMA writable_schema=OFF;")
            db.execute("DROP TRIGGER IF EXISTS trg_db_metadata_no_mode_change;")
            db.execute("DROP TRIGGER IF EXISTS trg_db_metadata_immutable;")
            # Recreate clean REAL_OPERATIONAL test DB for IA-12
            db.close()
            db_path.unlink()
            db_real = open_db(str(db_path), AS_OF, initialize=True)
            # Switch db_mode on fresh empty DB via direct schema init with REAL_OPERATIONAL
            db_real.close()
            db_path.unlink()
            ddl = (BRIDGE_DIR / "upstream/neon/PROVISIONAL_DATABASE_SCHEMA.sql").read_text(encoding="utf-8")
            ddl_real = ddl.replace("'SYNTHETIC_ISOLATED'", "'REAL_OPERATIONAL'", 1)
            c_real = sqlite3.connect(str(db_path))
            c_real.create_function("vg_as_of", 0, lambda: AS_OF)
            c_real.executescript(ddl_real)
            c_real.execute("INSERT INTO db_metadata VALUES (1, '0.2.1-provisional', 'REAL_OPERATIONAL', '2026-12-03T10:00:00Z', 'Asia/Kolkata');")
            c_real.execute("INSERT INTO seed_banks VALUES ('bank-1','R01','Real Test Workspace','மாதிரி','D',NULL,'V','OTHER',0,0,'2026-12-03T10:00:00Z');")
            c_real.execute("INSERT INTO seed_varieties VALUES ('var-1','bank-1','V01','PADDY','Var1','விதை1','[]',NULL,'TRADITIONAL_LANDRACE','RARE',1000,1,1,0,'2026-12-03T10:00:00Z');")
            c_real.execute("INSERT INTO agricultural_seasons VALUES ('sea-1','bank-1','S1',1,'SAMBA','2026-01-01','2027-01-31','2027-02-28','ACTIVE','2026-01-01T10:00:00Z');")
            c_real.execute("INSERT INTO seed_lots VALUES ('lot-1','bank-1','var-1','lot-1','2026-01-01','2027-03-01','OPENING_COUNT','PASSED','ELIGIBLE','RECORDED_MEASUREMENT',0,'2026-01-01T10:00:00Z');")
            c_real.execute("INSERT INTO conservation_criteria VALUES ('criteria-1','bank-1','var-1',1,10000,0.75,180,1000,'[\"SAMBA\",\"NAVARAI\"]',0,1,'coord',1,'2026-01-01T10:00:00Z');")
            c_real.execute("INSERT INTO quality_tests VALUES ('qt-1','bank-1','lot-1','2026-10-01','RAG_DOLL_CLOTH',100,90,NULL,NULL,0,0,'coord','PASSED',NULL,'2026-10-01T10:00:00Z');")
            c_real.execute("INSERT INTO stock_movements VALUES ('open-1','bank-1','lot-1','sea-1','OPENING_BALANCE',?,'open-1',1,NULL,'coord','2026-01-01','Opening real test','RECORDED_MEASUREMENT','2026-01-01T10:00:00Z');", (setup["opening_g"],))
            c_real.commit()
            c_real.close()
        else:
            db.close()

        app, coord_client, coord_csrf = make_authenticated_client(db_path, role="coordinator")
        _, view_client, view_csrf = make_authenticated_client(db_path, role="viewer")

        for step in req["steps"]:
            action = step["action"]
            args = step["args"]
            o = {}

            if action == "propose":
                r = coord_client.post("/v1/planning/allocation/draft", json={}, headers={"X-VG-CSRF": coord_csrf})
                assert r.status_code == 201, r.text
                p = r.json()
                drafts[args["draft"]] = p
                res = p["result"]
                o.update(
                    outcome="INFEASIBLE" if res["status"] == "INFEASIBLE" else "RESERVE_DEFICIT" if res["preExistingReserveDeficitGrams"] else "OK",
                    allocations={x["requestId"]: x["recommendedGrams"] for x in res["lines"] if x["recommendedGrams"]},
                    equity=res["metrics"]["minFulfillmentRatio"],
                    deficit_g=res["preExistingReserveDeficitGrams"],
                    raw={"httpStatus": r.status_code, "proposalId": p["proposalId"]},
                )
            elif action == "apply":
                p = drafts.get(args["draft"])
                pid = p["proposalId"] if p else args["draft"]
                key = args["key"]
                if args.get("inject_failure") == "mid_transaction":
                    # Disposable-DB test-only fault hook (never exposed over HTTP per Workstream 7)
                    db_f = open_db(str(db_path), AS_OF)
                    try:
                        def fault(stage):
                            if stage == "after_movement":
                                raise InjectedFailure(stage)
                        apply_allocation(db_f, Actor("coordinator-local", "coordinator"), pid, args["expected_revision"], key, "Fixture fault test", fault_hook=fault)
                    except InjectedFailure as exc:
                        o.update(outcome="ROLLED_BACK", raw={"faultStage": str(exc)})
                    finally:
                        db_f.close()
                else:
                    cli, csrf = (coord_client, coord_csrf) if args["role"] == "coordinator" else (view_client, view_csrf)
                    r = cli.post(
                        f"/v1/planning/allocation/{pid}/approve",
                        json={"expectedRevision": args["expected_revision"], "reason": "HTTP acceptance approval"},
                        headers={"X-VG-CSRF": csrf, "Idempotency-Key": key},
                    )
                    body = r.json()
                    if r.status_code == 200:
                        o.update(outcome="REPLAY" if body.get("idempotentReplay") else "OK", raw=body)
                        if p:
                            o["allocations"] = {x["requestId"]: x["recommendedGrams"] for x in p["result"]["lines"] if x["recommendedGrams"]}
                    elif r.status_code == 403:
                        o.update(outcome="FORBIDDEN", raw=body)
                    elif r.status_code == 409:
                        code = (body.get("detail") or {}).get("errorCode", "")
                        o.update(outcome="STALE" if code == "STALE_PROPOSAL" else "CONFLICT", raw=body)
                    else:
                        o.update(outcome="REJECTED", raw=body)
            elif action == "restart":
                # Recreate brand-new FastAPI app & client pointing to the same SQLite DB
                app, coord_client, coord_csrf = make_authenticated_client(db_path, role="coordinator")
                _, view_client, view_csrf = make_authenticated_client(db_path, role="viewer")
                rh = coord_client.get("/v1/health")
                assert rh.status_code == 200
                o.update(outcome="OK", raw=rh.json())
            elif action == "snapshot":
                rs = coord_client.get("/v1/snapshot")
                assert rs.status_code == 200
                o.update(outcome="OK", raw={"httpStatus": rs.status_code})
            elif action == "import":
                # IA-12: Attempt importing SYNTHETIC_FIXTURE CSV into REAL_OPERATIONAL workspace over real HTTP
                csv_payload = "lot_id,variety_id,lot_code,grams,provenance,received_date\nlot-syn-1,var-1,SYN1,5000,SYNTHETIC_FIXTURE,2026-12-03\n"
                rp = coord_client.post("/v1/imports/preview", json={"csvText": csv_payload}, headers={"X-VG-CSRF": coord_csrf})
                pbody = rp.json()
                rc = coord_client.post(
                    "/v1/imports/commit",
                    json={"csvText": csv_payload, "expectedPreviewDigest": pbody["previewDigest"], "expectedRevision": pbody["baseRevision"]},
                    headers={"X-VG-CSRF": coord_csrf},
                )
                assert rc.status_code == 422, rc.text
                o.update(outcome="REJECTED", raw={"httpStatus": rc.status_code, "detail": rc.json()})
            else:
                raise ValueError(f"Unsupported action: {action}")

            o["state"] = observe_db(db_path)
            obs.append(o)

    return {"protocol": "vg-acceptance/0.1", "case_id": cid, "observations": obs}


if __name__ == "__main__":
    print(json.dumps(run_journey(json.load(sys.stdin)), ensure_ascii=False, allow_nan=False))
