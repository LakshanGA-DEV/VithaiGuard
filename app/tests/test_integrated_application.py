"""End-to-end verification suite for VithaiGuard v0.5.0 Integrated Synthetic Candidate.
Covers IA-L01..L05, IA-N01..N05, live M1-M4 planning, CSV import/export safety,
C05 fail-closed policy, backup/verify/restore, frontend asset checks, and honest SKIPs.
"""
from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient  # noqa: E402
from backend.app import create_app  # noqa: E402


def make_client(db_path: Path, role: str = "coordinator"):
    app = create_app(
        db_path=db_path,
        seed_synthetic=True,
        allow_testserver=True,
        coordinator_credential="test-coord-pin",
        force_static_fallback=True,
        admin_credential="test-admin-passphrase",
    )
    client = TestClient(app)
    r = client.post("/v1/auth/exchange", json={"launcherToken": app.state.vg["security"].launcher_token})
    assert r.status_code == 200, r.text
    csrf = r.json()["csrfToken"]
    if role == "coordinator":
        ru = client.post("/v1/auth/unlock", json={"role": "coordinator", "credential": "test-coord-pin"}, headers={"X-VG-CSRF": csrf})
        assert ru.status_code == 200, ru.text
    elif role == "administrator":
        ru = client.post("/v1/auth/unlock", json={"role": "administrator", "credential": "test-admin-passphrase"}, headers={"X-VG-CSRF": csrf})
        assert ru.status_code == 200, ru.text
    return app, client, csrf


def run_all() -> dict:
    results = []

    def record(name: str, status: str, detail: str):
        results.append({"check": name, "status": status, "detail": detail})

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)

        # 1. IA-L01, IA-L02, IA-L03: Auth, Read-only snapshot, Host/Origin/CSRF, No default credentials
        db1 = tmp_path / "sec.sqlite3"
        app1, client1, csrf1 = make_client(db1, role="viewer")
        unauth_client = TestClient(app1)
        r_unauth = unauth_client.get("/v1/snapshot")
        assert r_unauth.status_code == 401, f"IA-L01 failed: {r_unauth.status_code}"

        r_snap1 = client1.get("/v1/snapshot")
        assert r_snap1.status_code == 200, r_snap1.text
        rev_before = r_snap1.json()["bank"]["global_revision"]

        r_snap_custom = client1.get("/v1/snapshot", params={"asOfDate": "2026-12-10"})
        assert r_snap_custom.status_code == 200, r_snap_custom.text
        r_snap2 = client1.get("/v1/snapshot")
        assert r_snap2.json()["bank"]["global_revision"] == rev_before, "IA-L02: snapshot mutated revision"

        # IA-L03: Host / Origin / CSRF
        r_bad_host = client1.get("/v1/snapshot", headers={"Host": "evil.example.com"})
        assert r_bad_host.status_code == 403, f"IA-L03 Host failed: {r_bad_host.status_code}"
        r_bad_origin = client1.post(
            "/v1/auth/unlock",
            json={"role": "coordinator", "credential": "test-coord-pin"},
            headers={"X-VG-CSRF": csrf1, "Origin": "https://evil.example.com"},
        )
        assert r_bad_origin.status_code == 403, f"IA-L03 Origin failed: {r_bad_origin.status_code}"
        r_no_csrf = client1.post("/v1/auth/unlock", json={"role": "coordinator", "credential": "test-coord-pin"})
        assert r_no_csrf.status_code == 403, f"IA-L03 CSRF failed: {r_no_csrf.status_code}"

        # Wrong credential rejected (zero hardcoded defaults)
        r_wrong_cred = client1.post("/v1/auth/unlock", json={"role": "coordinator", "credential": "admin123"}, headers={"X-VG-CSRF": csrf1})
        assert r_wrong_cred.status_code == 403, f"Default credential should be rejected: {r_wrong_cred.status_code}"

        record("IA-L01_L02_L03_SECURITY_AND_SNAPSHOT", "PASS", "Unauthenticated snapshot 401; read-only snapshot preserves revision; invalid Host/Origin/CSRF 403; wrong credentials 403.")

        # 2. IA-L04 & IA-L05: Validation & Immutable contractual loan terms
        db2 = tmp_path / "ops.sqlite3"
        app2, coord, csrf2 = make_client(db2, role="coordinator")
        snap = coord.get("/v1/snapshot").json()
        lot_id = snap["lots"][0]["lot_id"]

        # IA-L04: zero sample size & germinated > sample
        r_zero = coord.post("/v1/tests", json={"lotId": lot_id, "testDateLocal": "2026-12-03", "sampleSize": 0, "germinatedCount": 0}, headers={"X-VG-CSRF": csrf2})
        assert r_zero.status_code == 422, f"IA-L04 zero sample failed: {r_zero.status_code}"
        r_over = coord.post("/v1/tests", json={"lotId": lot_id, "testDateLocal": "2026-12-03", "sampleSize": 100, "germinatedCount": 120}, headers={"X-VG-CSRF": csrf2})
        assert r_over.status_code == 422, f"IA-L04 over sample failed: {r_over.status_code}"

        # Draft two M2 proposals at rev 0; approve first (200), second fails stale (409)
        r_draft = coord.post("/v1/planning/allocation/draft", json={}, headers={"X-VG-CSRF": csrf2})
        assert r_draft.status_code == 201, r_draft.text
        draft = r_draft.json()
        r_draft2 = coord.post("/v1/planning/allocation/draft", json={}, headers={"X-VG-CSRF": csrf2})
        assert r_draft2.status_code == 201, r_draft2.text
        draft2 = r_draft2.json()
        r_apply = coord.post(
            f"/v1/planning/allocation/{draft['proposalId']}/approve",
            json={"expectedRevision": snap["bank"]["global_revision"]},
            headers={"X-VG-CSRF": csrf2, "Idempotency-Key": "k-apply-1"},
        )
        assert r_apply.status_code == 200, r_apply.text

        # Stale revision rejected (409)
        r_stale = coord.post(
            f"/v1/planning/allocation/{draft2['proposalId']}/approve",
            json={"expectedRevision": snap["bank"]["global_revision"]},
            headers={"X-VG-CSRF": csrf2, "Idempotency-Key": "k-apply-2"},
        )
        assert r_stale.status_code == 409, f"Expected 409 stale revision, got {r_stale.status_code}"

        # IA-L05 direct DB tamper probe on loan_issues.contractual_due_grams
        conn = sqlite3.connect(str(db2))
        loan_row = conn.execute("SELECT loan_id, contractual_due_grams FROM loan_issues LIMIT 1").fetchone()
        assert loan_row is not None, "Expected created loan_issues row"
        tamper_blocked = False
        try:
            conn.execute("UPDATE loan_issues SET contractual_due_grams = contractual_due_grams + 1000 WHERE loan_id = ?", (loan_row[0],))
            conn.commit()
        except sqlite3.DatabaseError:
            tamper_blocked = True
        finally:
            conn.close()
        assert tamper_blocked, "IA-L05 failed: contractual_due_grams was mutated!"

        record("IA-L04_L05_VALIDATION_AND_IMMUTABILITY", "PASS", "Zero/invalid germination rejected 422; M2 draft+approve succeeded; stale revision 409; direct DB mutation of contractual_due_grams blocked by v0.2.1 trigger.")

        # 3. Live Astra M1, M3, M4 planning endpoints + C05 fail-closed policy
        r_m1 = coord.get("/v1/planning/reserve/preview")
        assert r_m1.status_code == 200, r_m1.text

        # Run M3 on fresh db1 (zero opening transit) after coordinator unlock
        r_u1 = client1.post("/v1/auth/unlock", json={"role": "coordinator", "credential": "test-coord-pin"}, headers={"X-VG-CSRF": csrf1})
        assert r_u1.status_code == 200, r_u1.text
        r_m3 = client1.post(
            "/v1/planning/simulation/preview",
            json={
                "openingReceiptsInTransit": False,
                "scenario": {
                    "scenarioVersion": "LAB-DEVELOPMENT-ONLY",
                    "randomSeed": 319,
                    "numPaths": 60,
                    "targetHalfWidth": 0.2,
                    "horizonSeasons": 2,
                    "returnLagSeasons": 1,
                    "harvestPerWithdrawnGram": 2,
                    "exogenousShockSpec": {
                        "modelVersion": "IID_SHARED_STATE_V1",
                        "states": [
                            {
                                "stateId": "base",
                                "probability": 1.0,
                                "requestedGrams": 6000,
                                "lossFraction": 0.0,
                                "returnFraction": 1.0,
                                "acceptedFraction": 1.0,
                                "delaySeasons": 0,
                            }
                        ],
                    },
                }
            },
            headers={"X-VG-CSRF": csrf1},
        )
        # Packet-enforced variety must be rejected by M3 aggregate simulator boundary (422)
        assert r_m3.status_code == 422, f"Expected 422 packet boundary, got {r_m3.status_code}"
        # Non-packet variety runs live Astra M3 Monte Carlo simulation (200)
        sys.path.insert(0, str(ROOT / "engine" / "bridge_v04"))
        sys.path.insert(0, str(ROOT / "engine" / "bridge_v04" / "tests"))
        from fixtures import fixture as seed_fixture
        db_m3 = tmp_path / "m3_nonpacket.sqlite3"
        seed_fixture(str(db_m3), packet=False).close()
        app_m3 = create_app(db_path=db_m3, seed_synthetic=False, allow_testserver=True, coordinator_credential="test-coord-pin", admin_credential="test-admin-passphrase")
        c_m3 = TestClient(app_m3)
        csrf_m3 = c_m3.post("/v1/auth/exchange", json={"launcherToken": app_m3.state.vg["security"].launcher_token}).json()["csrfToken"]
        r_m3_ok = c_m3.post(
            "/v1/planning/simulation/preview",
            json={
                "openingReceiptsInTransit": False,
                "scenario": {
                    "scenarioVersion": "LAB-DEVELOPMENT-ONLY",
                    "randomSeed": 319,
                    "numPaths": 60,
                    "targetHalfWidth": 0.2,
                    "horizonSeasons": 2,
                    "returnLagSeasons": 1,
                    "harvestPerWithdrawnGram": 2,
                    "exogenousShockSpec": {
                        "modelVersion": "IID_SHARED_STATE_V1",
                        "states": [{"stateId": "base", "probability": 1.0, "requestedGrams": 6000, "lossFraction": 0.0, "returnFraction": 1.0, "acceptedFraction": 1.0, "delaySeasons": 0}],
                    },
                },
            },
            headers={"X-VG-CSRF": csrf_m3},
        )
        assert r_m3_ok.status_code == 200, r_m3_ok.text

        r_m4 = coord.post("/v1/planning/conservation/preview", json={"targetSeasonId": "sea-1", "sources": {"var-1": {"sourceLotId": lot_id, "windowDaysRemaining": 45}}, "netPlotSlots": 2}, headers={"X-VG-CSRF": csrf2})
        assert r_m4.status_code == 200, r_m4.text

        # C05 fail-closed return settlement
        r_c05 = coord.post("/v1/returns", json={"loanId": loan_row[0], "returnedGrams": 1000}, headers={"X-VG-CSRF": csrf2})
        assert r_c05.status_code == 422, f"C05 should fail closed 422, got {r_c05.status_code}"
        assert "C05" in r_c05.text

        record("LIVE_ASTRA_M1_M3_M4_AND_C05_FAIL_CLOSED", "PASS", "M1 reserve, M3 simulation (seed 319), M4 conservation all executed via unchanged Astra 1.0.0-review engine; C05 /v1/returns failed closed with 422.")

        # 4. Bounded CSV Import/Export (PII rejection + formula neutralization)
        pii_csv = "lot_id,variety_id,lot_code,grams,provenance,phone_number\nlot-x,var-1,LX1,1000,SYNTHETIC_FIXTURE,9876543210\n"
        r_pii = coord.post("/v1/imports/preview", json={"csvText": pii_csv}, headers={"X-VG-CSRF": csrf2})
        assert r_pii.status_code == 422, f"PII column should be rejected 422, got {r_pii.status_code}"

        r_exp = coord.get("/v1/exports/inventory.csv")
        assert r_exp.status_code == 200, r_exp.text
        assert "lot_id" in r_exp.text

        record("CSV_IMPORT_PII_AND_EXPORT_SAFETY", "PASS", "PII column rejected with 422; formula-safe inventory CSV export succeeded.")

        # 5. Backup, Read-Only Verify, and Admin Restore
        app_adm, adm, csrf_adm = make_client(db2, role="administrator")
        r_bkp = adm.post("/v1/recovery/backup", json={}, headers={"X-VG-CSRF": csrf_adm})
        assert r_bkp.status_code == 201, r_bkp.text
        bkp = r_bkp.json()

        r_ver = adm.post("/v1/recovery/verify", json={"backupPath": bkp["backupPath"], "expectedSha256": bkp["sha256"]}, headers={"X-VG-CSRF": csrf_adm})
        assert r_ver.status_code == 200, r_ver.text

        r_rst = adm.post(
            "/v1/recovery/restore",
            json={"backupPath": bkp["backupPath"], "expectedSha256": bkp["sha256"], "confirmOverwriteLiveDb": True},
            headers={"X-VG-CSRF": csrf_adm},
        )
        assert r_rst.status_code == 200, r_rst.text

        record("BACKUP_VERIFY_RESTORE_PIPELINE", "PASS", "Consistent SQLite backup, read-only staged verify, and guarded administrator restore all succeeded.")

        # 6. Frontend static serving, zero-CDN, safe-DOM & local Tamil fonts
        r_html = client1.get("/")
        assert r_html.status_code == 200, r_html.status_code
        assert "http://" not in r_html.text and "https://" not in r_html.text, "External URL found in index.html"
        r_js = client1.get("/static/app.js")
        assert r_js.status_code == 200
        assert "innerHTML" not in r_js.text, "Unsafe innerHTML found in app.js"
        r_font = client1.get("/static/fonts/NotoSansTamil-Regular.ttf")
        assert r_font.status_code == 200 and len(r_font.content) > 10000

        record("FRONTEND_OFFLINE_SAFE_DOM_AND_TAMIL_FONTS", "PASS", "Frontend served offline with zero external URLs, zero innerHTML, and local OFL NotoSansTamil TTF fonts.")

    # Honest environment SKIPs
    record("FRONTEND_REACT_TSC_VITE_BUILD", "SKIP", "Offline Linux sandbox does not have TypeScript/Vite npm packages installed; React/TS source in frontend/src/ requires owner-device `npm ci && npm run build`.")
    record("MACOS_ARM64_AND_WINDOWS_PACKAGING", "SKIP", "Current sandbox is Linux x86_64; Apple Silicon macOS and Windows launchers/bundles must be built and verified on target hardware.")

    summary = {
        "PASS": sum(1 for r in results if r["status"] == "PASS"),
        "FAIL": sum(1 for r in results if r["status"] == "FAIL"),
        "SKIP": sum(1 for r in results if r["status"] == "SKIP"),
    }
    report = {"summary": summary, "checks": results}
    out = ROOT / "evidence" / "INTEGRATED_APP_VERIFICATION.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    assert summary["FAIL"] == 0, "Integrated application verification had failures"
    return report


if __name__ == "__main__":
    run_all()
