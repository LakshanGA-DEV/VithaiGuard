"""Clearly identified synthetic demonstration fixtures for VithaiGuard v0.8.2.
Never uses real operational data and never modifies Astra's mathematical restrictions."""
from __future__ import annotations

import sys
from pathlib import Path

CAND_ROOT = Path(__file__).resolve().parents[1]
BRIDGE_ROOT = CAND_ROOT / "engine" / "bridge_v04"
for p in (str(BRIDGE_ROOT), str(BRIDGE_ROOT / "tests")):
    if p not in sys.path:
        sys.path.insert(0, p)

from fixtures import AS_OF, VAR, fixture as seed_bridge_fixture  # noqa: E402


def seed_nonpacket_m1_demo_fixture(db_path: Path, as_of: str = AS_OF) -> None:
    """Seeds an isolated SYNTHETIC_ISOLATED workspace with enforce_whole_packets=0
    specifically for demonstrating Astra M1 multi-season aggregate shortage simulation
    without altering Astra's fail-closed packet-fragmentation boundary."""
    conn = seed_bridge_fixture(
        str(db_path),
        packet=False,
        reserve=2000,
        second_lot=True,
        opening_g=8000,
        held_g=2000,
    )
    try:
        conn.execute(
            """UPDATE seed_varieties
               SET name_en = 'Synthetic Non-Packet Bulk Variety (M1 Demo)',
                   name_ta = 'மாதிரி பொதி அல்லாத மொத்த விதை (M1 விளக்கம்)'
               WHERE variety_id = ?;""",
            (VAR,),
        )
        conn.commit()
    finally:
        conn.close()
