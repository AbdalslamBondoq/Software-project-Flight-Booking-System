"""Integration tests: search endpoints with the database (FR-04, FR-05)."""

from datetime import datetime, timedelta, timezone

import pytest

PASSWORD = "test-password-1"
TODAY = datetime.now(timezone.utc).date()
TRAVEL_DATE = str(TODAY + timedelta(days=30))


@pytest.fixture
def customer(new_client):
    client = new_client()
    account = {"name": "Lina", "email": "lina@example.com", "password": PASSWORD}
    assert client.post("/api/register", json=account).status_code == 201
    assert client.post("/api/login", json={"email": account["email"], "password": PASSWORD}).status_code == 200
    return client


@pytest.fixture
def route(admin):
    """An administrator adds three flights on one route. Returns the search for them."""
    origin = admin.post("/api/airports", json={"code": "AMM", "city": "Amman"}).json()["id"]
    destination = admin.post("/api/airports", json={"code": "DXB", "city": "Dubai"}).json()["id"]
    aircraft = admin.post("/api/aircraft", json={"registration": "FB-1", "model": "A320", "capacity": 12}).json()["id"]
    for number, departure, arrival, price in [
        ("FB101", "08:30", "11:35", "120.5"),
        ("FB102", "15:00", "18:00", "90"),
        ("FB103", "20:00", "23:00", "150"),
    ]:
        flight = {
            "flight_number": number,
            "origin_id": origin,
            "destination_id": destination,
            "aircraft_id": aircraft,
            "departure_time": f"{TRAVEL_DATE}T{departure}Z",
            "arrival_time": f"{TRAVEL_DATE}T{arrival}Z",
            "price": price,
        }
        assert admin.post("/api/flights", json=flight).status_code == 201
    return {"origin_id": origin, "destination_id": destination, "travel_date": TRAVEL_DATE}


def numbers(client, search, **options):
    response = client.get("/api/search/flights", params=search | options)
    assert response.status_code == 200
    return [flight["flight_number"] for flight in response.json()["flights"]]


def test_only_a_customer_can_search(new_client, admin, manager, customer, route):
    for path in ("/api/search/airports", "/api/search/flights"):
        assert new_client().get(path, params=route).status_code == 401
        assert admin.get(path, params=route).status_code == 403
        assert manager.get(path, params=route).status_code == 403


def test_customer_reads_airports_but_cannot_change_them(customer, route):
    airports = customer.get("/api/search/airports").json()
    assert [(airport["code"], airport["city"]) for airport in airports] == [("AMM", "Amman"), ("DXB", "Dubai")]
    assert customer.post("/api/search/airports", json={"code": "CAI", "city": "Cairo"}).status_code == 405
    assert customer.post("/api/airports", json={"code": "CAI", "city": "Cairo"}).status_code == 403


def test_search_returns_the_details_of_each_flight(customer, route):
    result = customer.get("/api/search/flights", params=route).json()
    assert result["message"] is None
    assert [flight["flight_number"] for flight in result["flights"]] == ["FB101", "FB102", "FB103"]
    first = result["flights"][0]
    del first["id"]
    assert first == {
        "flight_number": "FB101",
        "origin": "AMM",
        "origin_city": "Amman",
        "destination": "DXB",
        "destination_city": "Dubai",
        "departure_time": f"{TRAVEL_DATE}T08:30Z",
        "arrival_time": f"{TRAVEL_DATE}T11:35Z",
        "duration_minutes": 185,
        "aircraft_model": "A320",
        "price": "120.500",
        "status": "SCHEDULED",
        "available_seats": 12,
    }


def test_search_without_matches_returns_a_message(customer, route):
    next_day = str(TODAY + timedelta(days=31))
    result = customer.get("/api/search/flights", params=route | {"travel_date": next_day}).json()
    assert result == {"flights": [], "message": "No flights were found for this route and date."}


def test_results_are_filtered_and_sorted(customer, route):
    assert numbers(customer, route, max_price="120.5") == ["FB101", "FB102"]
    assert numbers(customer, route, from_time="15:00") == ["FB102", "FB103"]
    assert numbers(customer, route, to_time="15:00", sort="price_low") == ["FB102", "FB101"]
    assert numbers(customer, route, sort="price_high") == ["FB103", "FB101", "FB102"]
    result = customer.get("/api/search/flights", params=route | {"max_price": "10"}).json()
    assert result == {"flights": [], "message": "No flights match these filters. Change or clear them."}


def test_same_origin_and_destination_and_a_past_date_are_rejected(customer, route):
    same = customer.get("/api/search/flights", params=route | {"destination_id": route["origin_id"]})
    assert (same.status_code, same.json()["detail"]) == (422, "The origin and destination must be different.")
    past = customer.get("/api/search/flights", params=route | {"travel_date": str(TODAY - timedelta(days=1))})
    assert (past.status_code, past.json()["detail"]) == (422, "The travel date must be today or later.")


@pytest.mark.parametrize(
    "wrong",
    [
        {"travel_date": "tomorrow"},
        {"max_price": "0"},
        {"from_time": "24:00"},
        {"to_time": "9:5"},
        {"sort": "name"},
        {"max_prise": "10"},
    ],
)
def test_wrong_values_are_rejected(customer, route, wrong):
    assert customer.get("/api/search/flights", params=route | wrong).status_code == 422
