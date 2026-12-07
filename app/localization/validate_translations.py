"""Executable translation coverage, React literal t() key parity, placeholder parity, Tamil NFC, and Astra code validator."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path

PLACEHOLDER_RE = re.compile(r"\{([a-zA-Z0-9_]+)\}")
REACT_T_RE = re.compile(r'\bt\(\s*"([a-zA-Z0-9_.-]+)"')


def validate_all(loc_dir: Path) -> dict:
    en = json.loads((loc_dir / "en.json").read_text(encoding="utf-8"))
    ta = json.loads((loc_dir / "ta.json").read_text(encoding="utf-8"))
    astra_path = loc_dir.parent / "engine/bridge_v04/upstream/astra/REASON_WARNING_CODES.json"
    astra_codes = set(json.loads(astra_path.read_text(encoding="utf-8"))["codes"].keys())

    # Scan React source for all literal t("...") keys
    react_keys = set()
    src_root = loc_dir.parent / "frontend/src"
    if src_root.exists():
        for p in sorted(src_root.rglob("*.tsx")):
            react_keys.update(REACT_T_RE.findall(p.read_text(encoding="utf-8")))
        for p in sorted(src_root.rglob("*.ts")):
            if "__tests__" not in str(p):
                react_keys.update(REACT_T_RE.findall(p.read_text(encoding="utf-8")))

    missing_react_en = sorted(k for k in react_keys if k not in en)
    missing_react_ta = sorted(k for k in react_keys if k not in ta)

    missing_ta = sorted(set(en) - set(ta))
    extra_ta = sorted(set(ta) - set(en))
    missing_astra = sorted(c for c in astra_codes if f"astra.code.{c}" not in en or f"astra.code.{c}" not in ta)
    ph_mismatch = []
    nfc_err = []
    verify_cnt = 0
    for k in sorted(set(en) & set(ta)):
        if set(PLACEHOLDER_RE.findall(en[k])) != set(PLACEHOLDER_RE.findall(ta[k])):
            ph_mismatch.append(k)
        if unicodedata.normalize("NFC", ta[k]) != ta[k]:
            nfc_err.append(k)
        if "[VERIFY]" in ta[k]:
            verify_cnt += 1

    ok = not (missing_ta or extra_ta or missing_astra or ph_mismatch or nfc_err or missing_react_en or missing_react_ta)
    return {
        "status": "PASS" if ok else "FAIL",
        "totalKeys": len(en),
        "reactLiteralKeysScanned": len(react_keys),
        "missingReactKeysInEn": missing_react_en,
        "missingReactKeysInTa": missing_react_ta,
        "astraCodesCovered": len(astra_codes) - len(missing_astra),
        "astraCodesTotal": len(astra_codes),
        "missingInTa": missing_ta,
        "extraInTa": extra_ta,
        "missingAstraCodes": missing_astra,
        "placeholderMismatches": ph_mismatch,
        "nfcErrors": nfc_err,
        "verifyFlaggedCount": verify_cnt,
    }


if __name__ == "__main__":
    r = validate_all(Path(__file__).resolve().parent)
    print(json.dumps(r, indent=2, ensure_ascii=False))
    sys.exit(0 if r["status"] == "PASS" else 1)
