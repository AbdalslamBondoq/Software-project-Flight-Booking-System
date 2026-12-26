"""Rules for managing airports, aircraft, flights, and their seats (FR-15, FR-16)."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone

from .models import AircraftInput, AirportInput, FlightChanges, NewFlight

SEATS_PER_ROW = "ABCDEF"

FLIGHT_QUERY = """
SELECT flights.*, origin.code AS origin, destination.code AS destination,
       aircraft.registration AS aircraft, aircraft.capacity AS seats
FROM flights
JOIN airports AS origin ON origin.id = flights.origin_id
JOIN airports AS destination ON destination.id = flights.destination_id
JOIN aircraft ON aircraft.id = flights.aircraft_id
"""


class RuleBroken(Exception):
    """The request conflicts with a rule. The message is shown to the administrator."""


class NotFound(Exception):
    pass


@contextmanager
def _change(db: sqlite3.Connection, duplicate: str = "", reference: str = "") -> Iterator[None]:
    """Runs one change in a transaction and turns database constraint errors into messages."""
    try:
        with db:
            # Take the write lock first, so the rows checked here cannot change before the update.
            db.execute("BEGIN IMMEDIATE")
            yield
    except sqlite3.IntegrityError as error:
        if "UNIQUE" in str(error) and duplicate:
            raise RuleBroken(duplicate) from error
        if "FOREIGN KEY" in str(error) and reference:
            raise RuleBroken(reference) from error
        raise


def _get(db: sqlite3.Connection, table: str, row_id: int) -> sqlite3.Row:
    # The table name always comes from this file, never from a request.
    row = db.execute(f"SELECT * FROM {table} WHERE id = ?", (row_id,)).fetchone()
    if row is None:
        raise NotFound
    return row


# Airports

AIRPORT_DUPLICATE = "This airport code is already used."


def list_airports(db: sqlite3.Connection) -> list[sqlite3.Row]:
    return db.execute("SELECT * FROM airports ORDER BY code").fetchall()


def create_airport(db: sqlite3.Connection, airport: AirportInput) -> sqlite3.Row:
    with _change(db, duplicate=AIRPORT_DUPLICATE):
        cursor = db.execute("INSERT INTO airports (code, city) VALUES (?, ?)", (airport.code, airport.city))
    return _get(db, "airports", cursor.lastrowid)


def update_airport(db: sqlite3.Connection, airport_id: int, airport: AirportInput) -> sqlite3.Row:
    with _change(db, duplicate=AIRPORT_DUPLICATE):
        _get(db, "airports", airport_id)
        db.execute("UPDATE airports SET code = ?, city = ? WHERE id = ?", (airport.code, airport.city, airport_id))
    return _get(db, "airports", airport_id)


def delete_airport(db: sqlite3.Connection, airport_id: int) -> None:
    with _change(db, reference="This airport is used by a flight and cannot be deleted."):
        _get(db, "airports", airport_id)
        db.execute("DELETE FROM airports WHERE id = ?", (airport_id,))


# Aircraft

AIRCRAFT_DUPLICATE = "This registration is already used."


def list_aircraft(db: sqlite3.Connection) -> list[sqlite3.Row]:
    return db.execute("SELECT * FROM aircraft ORDER BY registration").fetchall()


def create_aircraft(db: sqlite3.Connection, aircraft: AircraftInput) -> sqlite3.Row:
    with _change(db, duplicate=AIRCRAFT_DUPLICATE):
        cursor = db.execute(
            "INSERT INTO aircraft (registration, model, capacity) VALUES (?, ?, ?)",
            (aircraft.registration, aircraft.model, aircraft.capacity),
        )
    return _get(db, "aircraft", cursor.lastrowid)


def update_aircraft(db: sqlite3.Connection, aircraft_id: int, aircraft: AircraftInput) -> sqlite3.Row:
    with _change(db, duplicate=AIRCRAFT_DUPLICATE):
        current = _get(db, "aircraft", aircraft_id)
        used = db.execute("SELECT 1 FROM flights WHERE aircraft_id = ?", (aircraft_id,)).fetchone()
        if used and aircraft.capacity != current["capacity"]:
            raise RuleBroken("This aircraft is used by a flight, so its capacity cannot be changed.")
        db.execute(
            "UPDATE aircraft SET registration = ?, model = ?, capacity = ? WHERE id = ?",
            (aircraft.registration, aircraft.model, aircraft.capacity, aircraft_id),
        )
    return _get(db, "aircraft", aircraft_id)


def delete_aircraft(db: sqlite3.Connection, aircraft_id: int) -> None:
    with _change(db, reference="This aircraft is used by a flight and cannot be deleted."):
        _get(db, "aircraft", aircraft_id)
        db.execute("DELETE FROM aircraft WHERE id = ?", (aircraft_id,))


# Flights

FLIGHT_DUPLICATE = "A flight with this number and departure time already exists."
FLIGHT_REFERENCE = "The selected airport or aircraft does not exist."


def utc_text(value: datetime) -> str:
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


def _flight_values(flight: NewFlight) -> tuple:
    departure, arrival = utc_text(flight.departure_time), utc_text(flight.arrival_time)
    if flight.origin_id == flight.destination_id:
        raise RuleBroken("The origin and destination must be different.")
    if arrival <= departure:
        raise RuleBroken("The arrival must be after the departure.")
    return (
        flight.flight_number,
        flight.origin_id,
        flight.destination_id,
        flight.aircraft_id,
        departure,
        arrival,
        int(flight.price * 1000),
    )


def seat_numbers(capacity: int) -> list[str]:
    """1A to 1F, then 2A, and so on."""
    width = len(SEATS_PER_ROW)
    return [f"{index // width + 1}{SEATS_PER_ROW[index % width]}" for index in range(capacity)]


def _create_seats(db: sqlite3.Connection, flight_id: int, aircraft_id: int) -> None:
    aircraft = db.execute("SELECT capacity FROM aircraft WHERE id = ?", (aircraft_id,)).fetchone()
    if aircraft is None:
        raise RuleBroken(FLIGHT_REFERENCE)
    db.executemany(
        "INSERT INTO seats (flight_id, seat_number) VALUES (?, ?)",
        [(flight_id, number) for number in seat_numbers(aircraft["capacity"])],
    )


def _has_taken_seats(db: sqlite3.Connection, flight_id: int) -> bool:
    query = "SELECT 1 FROM seats WHERE flight_id = ? AND status <> 'AVAILABLE'"
    return db.execute(query, (flight_id,)).fetchone() is not None


def get_flight(db: sqlite3.Connection, flight_id: int) -> sqlite3.Row:
    flight = db.execute(FLIGHT_QUERY + "WHERE flights.id = ?", (flight_id,)).fetchone()
    if flight is None:
        raise NotFound
    return flight


def list_flights(db: sqlite3.Connection) -> list[sqlite3.Row]:
    return db.execute(FLIGHT_QUERY + "ORDER BY flights.departure_time, flights.flight_number").fetchall()


def create_flight(db: sqlite3.Connection, flight: NewFlight) -> sqlite3.Row:
    values = _flight_values(flight)
    with _change(db, duplicate=FLIGHT_DUPLICATE, reference=FLIGHT_REFERENCE):
        cursor = db.execute(
            """INSERT INTO flights (flight_number, origin_id, destination_id, aircraft_id,
                                    departure_time, arrival_time, price_fils)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            values,
        )
        _create_seats(db, cursor.lastrowid, flight.aircraft_id)
    return get_flight(db, cursor.lastrowid)


def update_flight(db: sqlite3.Connection, flight_id: int, flight: FlightChanges) -> sqlite3.Row:
    values = _flight_values(flight)
    with _change(db, duplicate=FLIGHT_DUPLICATE, reference=FLIGHT_REFERENCE):
        new_aircraft = _get(db, "flights", flight_id)["aircraft_id"] != flight.aircraft_id
        if new_aircraft and _has_taken_seats(db, flight_id):
            raise RuleBroken("This flight has bookings, so its aircraft cannot be changed.")
        db.execute(
            """UPDATE flights SET flight_number = ?, origin_id = ?, destination_id = ?, aircraft_id = ?,
                                  departure_time = ?, arrival_time = ?, price_fils = ?, status = ?
               WHERE id = ?""",
            (*values, flight.status, flight_id),
        )
        if new_aircraft:
            db.execute("DELETE FROM seats WHERE flight_id = ?", (flight_id,))
            _create_seats(db, flight_id, flight.aircraft_id)
    return get_flight(db, flight_id)


def delete_flight(db: sqlite3.Connection, flight_id: int) -> None:
    with _change(db):
        _get(db, "flights", flight_id)
        if _has_taken_seats(db, flight_id):
            raise RuleBroken("This flight has bookings and cannot be deleted. Set its status to CANCELLED instead.")
        db.execute("DELETE FROM flights WHERE id = ?", (flight_id,))
