"""Simulated Airline Flight Data System and the import of its flights (FR-15).

Only `fetch_schedules` knows where the data comes from. A real airline API could
replace it without changing the import.
"""

import json
import os
import sqlite3
from datetime import datetime, time, timedelta, timezone
from pathlib import Path

from pydantic import ValidationError

from . import service
from .models import NewFlight

DEFAULT_PATH = Path(__file__).resolve().parents[2] / "data" / "airline_schedules.json"


class AirlineUnavailable(Exception):
    pass


def fetch_schedules() -> list[dict]:
    """Returns the airline's flights. The sample file stores days from today, so the flights stay in the future."""
    path = os.environ.get("AIRLINE_DATA", str(DEFAULT_PATH))
    try:
        records = json.loads(Path(path).read_text(encoding="utf-8"))
        today = datetime.now(timezone.utc).date()
        schedules = []
        for record in records:
            day = today + timedelta(days=record["days_from_today"])
            departure = datetime.combine(day, time.fromisoformat(record["departure"]), timezone.utc)
            schedules.append(
                {
                    "flight_number": record["flight_number"],
                    "origin": record["origin"],
                    "destination": record["destination"],
                    "aircraft": record["aircraft"],
                    "departure_time": departure,
                    "arrival_time": departure + timedelta(minutes=record["minutes"]),
                    "price": record["price"],
                }
            )
        return schedules
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise AirlineUnavailable from error


def import_flights(db: sqlite3.Connection) -> dict:
    """Saves the valid flights and reports each rejected flight with its reason."""
    schedules = fetch_schedules()
    airports = {airport["code"]: airport["id"] for airport in service.list_airports(db)}
    aircraft = {plane["registration"]: plane["id"] for plane in service.list_aircraft(db)}
    imported, rejected = 0, []
    for schedule in schedules:
        try:
            for code in (schedule["origin"], schedule["destination"]):
                if code not in airports:
                    raise service.RuleBroken(f"Airport {code} is not in the system.")
            if schedule["aircraft"] not in aircraft:
                raise service.RuleBroken(f"Aircraft {schedule['aircraft']} is not in the system.")
            flight = NewFlight(
                flight_number=schedule["flight_number"],
                origin_id=airports[schedule["origin"]],
                destination_id=airports[schedule["destination"]],
                aircraft_id=aircraft[schedule["aircraft"]],
                departure_time=schedule["departure_time"],
                arrival_time=schedule["arrival_time"],
                price=schedule["price"],
            )
            service.create_flight(db, flight)
            imported += 1
        except service.RuleBroken as error:
            rejected.append({"flight_number": str(schedule["flight_number"]), "reason": str(error)})
        except ValidationError as error:
            fields = ", ".join(str(problem["loc"][0]) for problem in error.errors())
            rejected.append({"flight_number": str(schedule["flight_number"]), "reason": f"Invalid value: {fields}."})
    return {"imported": imported, "rejected": rejected}
