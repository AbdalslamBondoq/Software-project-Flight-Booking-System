"""Component tests: flight rules with a real database, without HTTP."""

from datetime import datetime, timedelta, timezone

import pytest

from src.flights import service
from src.flights.models import AircraftInput, AirportInput, FlightChanges, NewFlight

DEPARTURE = datetime(2027, 1, 15, 8, 30, tzinfo=timezone.utc)


@pytest.fixture
def flight_data(db):
    """Two airports, a small and a large aircraft, and the details of a valid flight."""
    origin = service.create_airport(db, AirportInput(code="AMM", city="Amman"))["id"]
    destination = service.create_airport(db, AirportInput(code="DXB", city="Dubai"))["id"]
    small = service.create_aircraft(db, AircraftInput(registration="S1", model="Small", capacity=8))["id"]
    large = service.create_aircraft(db, AircraftInput(registration="L1", model="Large", capacity=20))["id"]
    details = {
        "flight_number": "FB101",
        "origin_id": origin,
        "destination_id": destination,
        "aircraft_id": small,
        "departure_time": DEPARTURE,
        "arrival_time": DEPARTURE + timedelta(hours=3),
        "price": "120.500",
    }
    return details, large


def seats(db, flight_id):
    return db.execute("SELECT seat_number, status FROM seats WHERE flight_id = ? ORDER BY id", (flight_id,)).fetchall()


def test_new_flight_gets_one_available_seat_for_each_place(db, flight_data):
    flight = service.create_flight(db, NewFlight(**flight_data[0]))
    rows = seats(db, flight["id"])
    assert [row["seat_number"] for row in rows] == ["1A", "1B", "1C", "1D", "1E", "1F", "2A", "2B"]
    assert {row["status"] for row in rows} == {"AVAILABLE"}
    assert flight["status"] == "SCHEDULED"


def test_rejected_flight_leaves_no_seats(db, flight_data):
    service.create_flight(db, NewFlight(**flight_data[0]))
    with pytest.raises(service.RuleBroken, match="already exists"):
        service.create_flight(db, NewFlight(**flight_data[0]))
    assert db.execute("SELECT COUNT(*) FROM seats").fetchone()[0] == 8


def test_times_are_stored_in_utc(db, flight_data):
    amman = timezone(timedelta(hours=3))
    local = flight_data[0] | {"departure_time": datetime(2027, 1, 15, 11, 30, tzinfo=amman)}
    assert service.create_flight(db, NewFlight(**local))["departure_time"] == "2027-01-15T08:30Z"


def test_changing_the_aircraft_creates_the_seats_again(db, flight_data):
    details, large = flight_data
    flight = service.create_flight(db, NewFlight(**details))
    service.update_flight(db, flight["id"], FlightChanges(**details | {"aircraft_id": large}, status="SCHEDULED"))
    assert len(seats(db, flight["id"])) == 20


def test_deleting_a_flight_deletes_its_seats(db, flight_data):
    flight = service.create_flight(db, NewFlight(**flight_data[0]))
    service.delete_flight(db, flight["id"])
    assert seats(db, flight["id"]) == []


def test_flight_with_a_booked_seat_can_only_be_cancelled(db, flight_data):
    details, large = flight_data
    flight_id = service.create_flight(db, NewFlight(**details))["id"]
    with db:
        db.execute("UPDATE seats SET status = 'BOOKED' WHERE flight_id = ? AND seat_number = '1A'", (flight_id,))
    with pytest.raises(service.RuleBroken, match="cannot be deleted"):
        service.delete_flight(db, flight_id)
    with pytest.raises(service.RuleBroken, match="aircraft cannot be changed"):
        service.update_flight(db, flight_id, FlightChanges(**details | {"aircraft_id": large}, status="SCHEDULED"))
    changed = service.update_flight(db, flight_id, FlightChanges(**details, status="CANCELLED"))
    assert changed["status"] == "CANCELLED"
    assert len(seats(db, flight_id)) == 8
