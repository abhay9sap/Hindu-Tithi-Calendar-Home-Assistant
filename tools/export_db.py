"""Export tithi start times from hindu_lunar_calender.db to the integration's data file.

Tithi transitions are geocentric (Sun/Moon longitudes seen from Earth's centre),
so the same instants apply everywhere. Only the `mytithi` table is needed; the
location-specific sunrise is computed inside Home Assistant.

Usage:
    python tools/export_db.py [path/to/hindu_lunar_calender.db]
"""

from __future__ import annotations

import json
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "hindu_lunar_calender.db"
OUTPUT = ROOT / "custom_components" / "hindu_tithi" / "data" / "tithis.json"

IST = timezone(timedelta(hours=5, minutes=30))


def export(db_path: Path) -> dict:
    with sqlite3.connect(db_path) as conn:
        rows = conn.execute("SELECT date, tithi FROM mytithi ORDER BY date").fetchall()
    if not rows:
        raise SystemExit(f"No rows in mytithi table of {db_path}")

    starts: list[int] = []
    prev_tithi = None
    for date_str, tithi in rows:
        if prev_tithi is not None and tithi != prev_tithi % 30 + 1:
            raise SystemExit(f"Gap in tithi sequence at {date_str}: {prev_tithi} -> {tithi}")
        ist = datetime.strptime(date_str, "%Y-%m-%d %H:%M:%S.%f").replace(tzinfo=IST)
        starts.append(round(ist.timestamp()))
        prev_tithi = tithi

    return {
        "version": 1,
        "description": "Unix start time (UTC seconds) of each consecutive tithi; "
        "tithi numbers run 1-30 (1-15 Shukla, 16-30 Krishna).",
        "first_tithi": rows[0][1],
        "starts": starts,
    }


def main() -> None:
    db_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_DB
    data = export(db_path)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    first = datetime.fromtimestamp(data["starts"][0], timezone.utc)
    last = datetime.fromtimestamp(data["starts"][-1], timezone.utc)
    print(f"Wrote {len(data['starts'])} tithis ({first:%Y-%m-%d} to {last:%Y-%m-%d} UTC) to {OUTPUT}")


if __name__ == "__main__":
    main()
