"""Component tests: search rules with a real database, without HTTP (FR-04, FR-05)."""

from datetime import date, datetime, timedelta, timezone

import pytest

from src.flights import service as flights
from src.flights.models import AircraftInput, AirportInput, FlightChanges, NewFlight
from src.search import service
from src.search.models import FlightSearch

NOW = datetime(2027, 1, 15, 10, 0, tzinfo=timezone.utc)


@pytest.fixture
def route(db):
    origin = flights.create_airport(db, AirportInput(code="AMM", city="Amman"))["id"]
    destination = flights.create_airport(db, AirportInput(code="DXB", city="Dubai"))["id"]
    return {"origin_id": origin, "destination_id": destination}


@pytest.fixture
def add_flight(db, route):
    aircraft = flights.create_aircraft(db, AircraftInput(registration="S1", model="Small", capacity=3))["id"]

    def add(number, departure, price="100", status="SCHEDULED", **changes):
        details = {
            "flight_number": number,
            **route,
            "aircraft_id": aircraft,
            "departure_time": departure,
            "arrival_time": departure + timedelta(hours=3),
            "price": price,
        } | changes
        flight = flights.create_flight(db, NewFlight(**details))
        if status != "SCHEDULED":
            flights.update_flight(db, flight["id"], FlightChanges(**details, status=status))
        return flight["id"]

    return add


@pytest.fixture
def find(db, route):
    def run(**options):
        search = FlightSearch(**({**route, "travel_date": date(2027, 1, 15)} | options))
        found, message = service.find_flights(db, search, NOW)
        return [flight["flight_number"] for flight in found], message

    return run


def at(hour, minute=0, day=15):
    return datetime(2027, 1, day, hour, minute, tzinfo=timezone.utc)


def test_only_the_searched_route_and_date_are_returned(add_flight, find, route):
    add_flight("FB1", at(12))
    add_flight("FB2", at(0, 0, day=16))
    add_flight("FB3", at(12), origin_id=route["destination_id"], destination_id=route["origin_id"])
    assert find() == (["FB1"], None)


def test_travel_date_is_the_departure_date_in_utc(add_flight, find):
    amman = timezone(timedelta(hours=3))
    # 01:30 on 16 January in Amman is 22:30 on 15 January in UTC.
    add_flight("FB1", datetime(2027, 1, 16, 1, 30, tzinfo=amman))
    assert find() == (["FB1"], None)
    assert find(travel_date=date(2027, 1, 16)) == ([], service.NO_FLIGHTS)


def test_cancelled_and_departed_flights_are_left_out_and_delayed_flights_stay(add_flight, find):
    add_flight("FB1", at(9, 59))
    add_flight("FB2", at(10, 0))
    add_flight("FB3", at(10, 1))
    add_flight("FB4", at(12), status="CANCELLED")
    add_flight("FB5", at(13), status="DELAYED")
    assert find() == (["FB3", "FB5"], None)


def test_only_available_seats_are_counted_and_a_full_flight_stays(db, add_flight, route):
    flight_id = add_flight("FB1", at(12))
    search = FlightSearch(**route, travel_date=date(2027, 1, 15))

    def available():
        return service.find_flights(db, search, NOW)[0][0]["available_seats"]

    assert available() == 3
    db.execute("UPDATE seats SET status = 'HELD' WHERE flight_id = ? AND seat_number = '1A'", (flight_id,))
    db.execute("UPDATE seats SET status = 'BOOKED' WHERE flight_id = ? AND seat_number = '1B'", (flight_id,))
    assert available() == 1
    db.execute("UPDATE seats SET status = 'BOOKED'")
    assert available() == 0


def test_filter_limits_are_included_and_work_together(add_flight, find):
    add_flight("FB1", at(11), price="50")
    add_flight("FB2", at(12), price="80.500")
    add_flight("FB3", at(13), price="80.501")
    add_flight("FB4", at(14), price="60")
    assert find(max_price="80.5")[0] == ["FB1", "FB2", "FB4"]
    assert find(from_time="12:00", to_time="13:00")[0] == ["FB2", "FB3"]
    assert find(max_price="80.5", from_time="12:00", to_time="13:00")[0] == ["FB2"]


def test_equal_prices_are_ordered_by_departure_time(add_flight, find):
    add_flight("FB1", at(14), price="60")
    add_flight("FB2", at(12), price="90")
    add_flight("FB3", at(11), price="60")
    assert find()[0] == ["FB3", "FB2", "FB1"]
    assert find(sort="price_low")[0] == ["FB3", "FB1", "FB2"]
    assert find(sort="price_high")[0] == ["FB2", "FB3", "FB1"]


def test_each_empty_result_has_its_own_message(add_flight, find):
    assert find() == ([], service.NO_FLIGHTS)
    add_flight("FB1", at(12), price="100")
    assert find(max_price="99") == ([], service.NO_FILTER_MATCH)


@pytest.mark.parametrize(
    ("options", "message"),
    [
        ({"travel_date": date(2027, 1, 14)}, "today or later"),
        ({"from_time": "12:01", "to_time": "12:00"}, "must not be after its end"),
        ({"destination_id": 999}, "does not exist"),
    ],
)
def test_invalid_searches_are_rejected(find, options, message):
    with pytest.raises(service.InvalidSearch, match=message):
        find(**options)
