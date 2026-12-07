"""v0.9.2 security hardening tests.

Static checks (always run):
  * every f-string SQL statement in backend/ interpolates only an approved, internal identifier
  * backup table names are validated before they reach SQL (recovery.py)
  * generated record IDs carry 64 random bits (S4)

Runtime checks (run when FastAPI and httpx are installed, e.g. on the owner host):
  * security headers on normal, rejected and static responses (S1)
  * SQL injection payloads are stored as plain data and do not alter the schema
  * unlock lockout expires after the window instead of lasting until restart (S3)
"""
from __future__ import annotations

import ast
import importlib.util
import re
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(BACKEND))

HAVE_FASTAPI = importlib.util.find_spec("fastapi") is not None and importlib.util.find_spec("httpx") is not None

# f-string SQL is allowed only where the interpolated value is a fixed internal
# table name or has passed _safe_identifier(). Keyed by "file:variable".
APPROVED_FSTRING_SQL = {
    "domain_integrity.py:table",  # _rows(): called only with literal table names
    "migrations.py:t",            # iterates a hard-coded table list
    "recovery.py:tbl",            # validated by _safe_identifier() first
}

INJECTION = "x'); DROP TABLE seed_lots; --"


def _fstring_sql_calls(path: Path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)):
            continue
        if node.func.attr not in {"execute", "executemany", "executescript"} or not node.args:
            continue
        arg = node.args[0]
        if isinstance(arg, ast.JoinedStr):
            names = sorted({n.id for v in arg.values if isinstance(v, ast.FormattedValue) for n in ast.walk(v.value) if isinstance(n, ast.Name)})
            yield node.lineno, names
        elif isinstance(arg, ast.BinOp):
            if not _only_constants_and_quoted_identifiers(arg):
                yield node.lineno, ["<concatenation>"]
        elif isinstance(arg, ast.Call) and getattr(arg.func, "attr", "") == "format":
            yield node.lineno, ["<str.format>"]


def _only_constants_and_quoted_identifiers(expr: ast.AST) -> bool:
    """'DROP VIEW ' + _q(name) is safe: migrations._q() doubles embedded quotes."""
    if isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Add):
        return _only_constants_and_quoted_identifiers(expr.left) and _only_constants_and_quoted_identifiers(expr.right)
    if isinstance(expr, ast.Constant) and isinstance(expr.value, str):
        return True
    return isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name) and expr.func.id == "_q"


class StaticSqlInjectionGuard(unittest.TestCase):
    def test_no_unapproved_dynamic_sql(self):
        offenders = []
        for path in sorted(BACKEND.glob("*.py")):
            for lineno, names in _fstring_sql_calls(path):
                for name in names:
                    if f"{path.name}:{name}" not in APPROVED_FSTRING_SQL:
                        offenders.append(f"{path.name}:{lineno} interpolates {name}")
        self.assertEqual(offenders, [], "Dynamic SQL must use ? parameters; table names need an approved, validated identifier")

    def test_id_generators_use_64_random_bits(self):
        for path in sorted(BACKEND.glob("*.py")):
            src = path.read_text(encoding="utf-8")
            self.assertNotIn("token_hex(4)", src, f"{path.name} still generates 32-bit IDs")

    def test_recovery_validates_backup_table_names(self):
        from recovery import _safe_identifier

        self.assertEqual(_safe_identifier("seed_lots"), "seed_lots")
        for bad in ['seed_lots"; DROP TABLE x; --', "a b", "", "1abc", "x" * 65, 'q")--']:
            with self.assertRaises(ValueError, msg=bad):
                _safe_identifier(bad)

    def test_recovery_rejects_crafted_backup(self):
        from recovery import compute_logical_state

        with tempfile.TemporaryDirectory() as td:
            db_path = Path(td) / "crafted.sqlite3"
            conn = sqlite3.connect(db_path)
            conn.executescript(
                """
                CREATE TABLE db_metadata(singleton_id INTEGER, schema_version TEXT, db_mode TEXT);
                INSERT INTO db_metadata VALUES (1, 'x', 'y');
                CREATE TABLE stock_movements(delta_grams INTEGER);
                CREATE TABLE loan_issues(id INTEGER);
                CREATE TABLE quality_tests(id INTEGER);
                CREATE TABLE seed_banks(global_revision INTEGER);
                CREATE TABLE audit_events(id INTEGER);
                CREATE TABLE "evil"" ; DROP TABLE seed_banks; --"(a INTEGER);
                """
            )
            conn.commit()
            conn.close()
            with self.assertRaises(Exception):
                compute_logical_state(db_path)
            conn = sqlite3.connect(db_path)
            self.assertEqual(conn.execute("SELECT count(*) FROM sqlite_master WHERE name='seed_banks'").fetchone()[0], 1)
            conn.close()


@unittest.skipUnless(HAVE_FASTAPI, "FastAPI/httpx not installed; runtime security checks run on the owner host")
class RuntimeSecurityChecks(unittest.TestCase):
    def setUp(self):
        from fastapi.testclient import TestClient
        from backend.app import create_app

        self._td = tempfile.TemporaryDirectory()
        self.app = create_app(
            db_path=Path(self._td.name) / "sec.sqlite3",
            seed_synthetic=True,
            allow_testserver=True,
            coordinator_credential="test-coord-pin",
            admin_credential="test-admin-passphrase",
        )
        self.client = TestClient(self.app)
        r = self.client.post("/v1/auth/exchange", json={"launcherToken": self.app.state.vg["security"].launcher_token})
        self.assertEqual(r.status_code, 200, r.text)
        self.csrf = r.json()["csrfToken"]

    def tearDown(self):
        self.client.close()
        self._td.cleanup()

    def _unlock(self, credential: str):
        return self.client.post(
            "/v1/auth/unlock", json={"role": "coordinator", "credential": credential}, headers={"X-VG-CSRF": self.csrf}
        )

    def _assert_headers(self, resp):
        from security import SECURITY_HEADERS

        for name, value in SECURITY_HEADERS.items():
            self.assertEqual(resp.headers.get(name), value, f"{name} missing on {resp.request.url}")

    def test_security_headers_everywhere(self):
        self._assert_headers(self.client.get("/v1/health"))
        self._assert_headers(self.client.get("/"))
        self._assert_headers(self.client.get("/v1/health", headers={"Host": "evil.example"}))
        csp = self.client.get("/v1/health").headers["Content-Security-Policy"]
        self.assertIn("script-src 'self'", csp)
        self.assertIn("frame-ancestors 'none'", csp)

    def test_sql_injection_payload_is_stored_as_data(self):
        self.assertEqual(self._unlock("test-coord-pin").status_code, 200)
        r = self.client.post(
            "/v1/varieties",
            json={"varietyId": "var-inj-1", "varietyCode": INJECTION, "nameEn": INJECTION, "nameTa": INJECTION},
            headers={"X-VG-CSRF": self.csrf},
        )
        self.assertEqual(r.status_code, 201, r.text)
        lots = self.client.get("/v1/lots")
        self.assertEqual(lots.status_code, 200, lots.text)  # seed_lots still exists
        conn = sqlite3.connect(Path(self._td.name) / "sec.sqlite3")
        try:
            row = conn.execute("SELECT variety_code FROM seed_varieties WHERE variety_id='var-inj-1'").fetchone()
        finally:
            conn.close()
        self.assertIsNotNone(row)
        self.assertEqual(row[0], INJECTION)

    def test_injection_in_query_parameters_does_not_error(self):
        r = self.client.get("/v1/planning/reserve/preview", params={"seasonId": INJECTION, "varietyId": "' OR '1'='1"})
        self.assertLess(r.status_code, 500, r.text)
        r = self.client.get("/v1/lots", params={"asOfDate": "2026-01-01' OR 1=1 --"})
        self.assertEqual(r.status_code, 422)

    def test_unlock_lockout_expires(self):
        import security

        sec = self.app.state.vg["security"]
        for _ in range(security.UNLOCK_MAX_FAILURES):
            self.assertEqual(self._unlock("wrong-pin").status_code, 403)
        self.assertEqual(self._unlock("test-coord-pin").status_code, 429)
        sec._lockout_until_mono = 0.0  # simulate the window passing
        self.assertEqual(self._unlock("test-coord-pin").status_code, 200)


if __name__ == "__main__":
    unittest.main()
