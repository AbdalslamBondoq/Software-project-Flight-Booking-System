"""Rules for finding flights (FR-04).

The rules are described in docs/search_specification.md.
"""

import sqlite3
from datetime import datetime, timezone

from ..flights.service import utc_text
from .models import FlightSearch

NO_FLIGHTS = "No flights were found for this route and date."

# Times are UTC text, so the first ten characters are the departure date in UTC.
SEARCH_QUERY = """
SELECT flights.id, flights.flight_number, flights.departure_time, flights.arrival_time,
       flights.price_fils, flights.status, aircraft.model AS aircraft_model,
       origin.code AS origin, origin.city AS origin_city,
       destination.code AS destination, destination.city AS destination_city,
       (SELECT COUNT(*) FROM seats
        WHERE seats.flight_id = flights.id AND seats.status = 'AVAILABLE') AS available_seats
FROM flights
JOIN airports AS origin ON origin.id = flights.origin_id
JOIN airports AS destination ON destination.id = flights.destination_id
JOIN aircraft ON aircraft.id = flights.aircraft_id
WHERE flights.origin_id = ? AND flights.destination_id = ?
  AND substr(flights.departure_time, 1, 10) = ?
  AND flights.departure_time > ?
  AND flights.status <> 'CANCELLED'
ORDER BY flights.departure_time, flights.flight_number
"""


class InvalidSearch(Exception):
    """The search breaks a rule. The message is shown to the customer."""


def _check(db: sqlite3.Connection, search: FlightSearch, now: datetime) -> None:
    if search.origin_id == search.destination_id:
        raise InvalidSearch("The origin and destination must be different.")
    if search.travel_date < now.date():
        raise InvalidSearch("The travel date must be today or later.")
    query = "SELECT COUNT(*) FROM airports WHERE id IN (?, ?)"
    if db.execute(query, (search.origin_id, search.destination_id)).fetchone()[0] != 2:
        raise InvalidSearch("The selected airport does not exist.")


def find_flights(
    db: sqlite3.Connection, search: FlightSearch, now: datetime | None = None
) -> tuple[list[sqlite3.Row], str | None]:
    """Returns the matching flights, and a message when there are none."""
    now = now or datetime.now(timezone.utc)
    _check(db, search, now)
    values = (search.origin_id, search.destination_id, search.travel_date.isoformat(), utc_text(now))
    found = db.execute(SEARCH_QUERY, values).fetchall()
    return found, None if found else NO_FLIGHTS
