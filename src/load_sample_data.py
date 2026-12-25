"""Adds the demo airports and aircraft: python -m src.load_sample_data

It can be run again safely. Records that already exist are kept as they are.
"""

import json
from pathlib import Path

from . import database
from .flights import service
from .flights.models import AircraftInput, AirportInput

SAMPLE_FILE = Path(__file__).resolve().parent.parent / "data" / "airports_and_aircraft.json"


def main() -> None:
    path = database.database_path()
    database.create_tables(path)
    sample = json.loads(SAMPLE_FILE.read_text(encoding="utf-8"))
    actions = [(service.create_airport, AirportInput(**record)) for record in sample["airports"]]
    actions += [(service.create_aircraft, AircraftInput(**record)) for record in sample["aircraft"]]
    added = 0
    db = database.connect(path)
    try:
        for create, record in actions:
            try:
                create(db, record)
                added += 1
            except service.RuleBroken:
                pass
    finally:
        db.close()
    print(f"Added {added} of {len(actions)} records. The others already exist.")


if __name__ == "__main__":
    main()
