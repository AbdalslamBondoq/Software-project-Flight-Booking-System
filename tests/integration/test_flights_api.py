"""Integration tests: flight administration endpoints with the database (FR-15, FR-16, NFR-04)."""

import json

import pytest

PASSWORD = "test-password-1"


@pytest.fixture
def records(admin):
    """Creates two airports and one aircraft, and returns the details of a valid flight."""
    origin = admin.post("/api/airports", json={"code": "amm", "city": "Amman"}).json()
    destination = admin.post("/api/airports", json={"code": "DXB", "city": "Dubai"}).json()
    aircraft = admin.post("/api/aircraft", json={"registration": "FB-1", "model": "A320", "capacity": 12}).json()
    return {
        "flight_number": "FB101",
        "origin_id": origin["id"],
        "destination_id": destination["id"],
        "aircraft_id": aircraft["id"],
        "departure_time": "2027-01-15T08:30Z",
        "arrival_time": "2027-01-15T11:30Z",
        "price": "120.5",
    }


# NFR-04 Only airline administrators

def test_other_roles_cannot_use_any_administration_endpoint(new_client, manager):
    visitor, customer = new_client(), new_client()
    account = {"name": "Lina", "email": "lina@example.com", "password": PASSWORD}
    customer.post("/api/register", json=account)
    customer.post("/api/login", json={"email": account["email"], "password": PASSWORD})
    requests = [("POST", "/api/flights/import")]
    for path in ("/api/airports", "/api/aircraft", "/api/flights"):
        requests += [("GET", path), ("POST", path), ("PUT", path + "/1"), ("DELETE", path + "/1")]
    for client, expected in [(visitor, 401), (customer, 403), (manager, 403)]:
        for method, path in requests:
            assert client.request(method, path).status_code == expected, (method, path)


# FR-16 Airports and aircraft

def test_admin_edits_and_deletes_an_unused_airport(admin):
    airport = admin.post("/api/airports", json={"code": "amm", "city": "Aman"}).json()
    assert airport["code"] == "AMM"
    path = f"/api/airports/{airport['id']}"
    assert admin.put(path, json={"code": "AMM", "city": "Amman"}).json()["city"] == "Amman"
    assert admin.delete(path).status_code == 204
    assert admin.get("/api/airports").json() == []
    assert admin.delete(path).status_code == 404


def test_admin_edits_and_deletes_an_unused_aircraft(admin):
    aircraft = admin.post("/api/aircraft", json={"registration": "fb-1", "model": "A320", "capacity": 12}).json()
    path = f"/api/aircraft/{aircraft['id']}"
    changes = {"registration": "FB-1", "model": "A321", "capacity": 20}
    assert admin.put(path, json=changes).json() == changes | {"id": aircraft["id"]}
    assert admin.delete(path).status_code == 204
    assert admin.get("/api/aircraft").json() == []


def test_duplicate_code_and_registration_are_rejected(admin, records):
    assert admin.post("/api/airports", json={"code": "AMM", "city": "Other"}).status_code == 409
    assert admin.post("/api/aircraft", json={"registration": "fb-1", "model": "X", "capacity": 5}).status_code == 409


@pytest.mark.parametrize("code", ["AM", "AMMM", "A1M", ""])
def test_airport_code_must_have_three_letters(admin, code):
    assert admin.post("/api/airports", json={"code": code, "city": "Amman"}).status_code == 422


@pytest.mark.parametrize("capacity", [0, 601])
def test_capacity_must_be_between_1_and_600(admin, capacity):
    aircraft = {"registration": "FB-2", "model": "A320", "capacity": capacity}
    assert admin.post("/api/aircraft", json=aircraft).status_code == 422


def test_airport_and_aircraft_used_by_a_flight_are_protected(admin, records):
    flight = admin.post("/api/flights", json=records).json()
    aircraft = f"/api/aircraft/{records['aircraft_id']}"
    assert admin.delete(f"/api/airports/{records['origin_id']}").status_code == 409
    assert admin.delete(f"/api/airports/{records['destination_id']}").status_code == 409
    assert admin.delete(aircraft).status_code == 409
    assert admin.put(aircraft, json={"registration": "FB-1", "model": "A320", "capacity": 13}).status_code == 409
    assert admin.put(aircraft, json={"registration": "FB-1", "model": "A320neo", "capacity": 12}).status_code == 200
    admin.delete(f"/api/flights/{flight['id']}")
    assert admin.delete(aircraft).status_code == 204


# FR-15 Flights

def test_admin_adds_edits_and_deletes_a_flight(admin, records):
    created = admin.post("/api/flights", json=records)
    assert created.status_code == 201
    flight = created.json()
    assert (flight["origin"], flight["destination"], flight["seats"]) == ("AMM", "DXB", 12)
    assert (flight["price"], flight["status"]) == ("120.500", "SCHEDULED")
    path = f"/api/flights/{flight['id']}"
    changed = admin.put(path, json=records | {"price": "99.250", "status": "DELAYED"}).json()
    assert (changed["price"], changed["status"]) == ("99.250", "DELAYED")
    assert admin.delete(path).status_code == 204
    assert admin.get("/api/flights").json() == []


@pytest.mark.parametrize(
    "change, expected",
    [
        ({"arrival_time": "2027-01-15T08:30Z"}, 409),
        ({"aircraft_id": 999}, 409),
        ({"destination_id": 999}, 409),
        ({"price": "0"}, 422),
        ({"price": "10.1234"}, 422),
        ({"departure_time": "2027-01-15T08:30"}, 422),
        ({"flight_number": "101"}, 422),
    ],
)
def test_invalid_flight_is_rejected(admin, records, change, expected):
    assert admin.post("/api/flights", json=records | change).status_code == expected
    assert admin.get("/api/flights").json() == []


def test_origin_and_destination_must_differ(admin, records):
    same = records | {"destination_id": records["origin_id"]}
    assert admin.post("/api/flights", json=same).status_code == 409


# FR-15 Import from the simulated airline system

@pytest.fixture
def airline(tmp_path, monkeypatch):
    """Replaces the airline's data with the given records."""
    path = tmp_path / "airline.json"
    monkeypatch.setenv("AIRLINE_DATA", str(path))
    valid = {
        "flight_number": "FB500",
        "origin": "AMM",
        "destination": "DXB",
        "aircraft": "FB-1",
        "days_from_today": 5,
        "departure": "10:00",
        "minutes": 180,
        "price": "80",
    }
    return lambda *changes: path.write_text(json.dumps([valid | change for change in changes]))


def test_import_saves_valid_flights_and_explains_the_rejected_ones(admin, records, airline):
    airline(
        {},
        {"flight_number": "FB501", "origin": "XXX"},
        {"flight_number": "FB502", "aircraft": "NONE"},
        {"flight_number": "FB503", "price": "0"},
        {"flight_number": "FB504", "minutes": 0},
    )
    result = admin.post("/api/flights/import").json()
    assert result["imported"] == 1
    assert {item["flight_number"]: item["reason"] for item in result["rejected"]} == {
        "FB501": "Airport XXX is not in the system.",
        "FB502": "Aircraft NONE is not in the system.",
        "FB503": "Invalid value: price.",
        "FB504": "The arrival must be after the departure.",
    }
    flights = admin.get("/api/flights").json()
    assert [(flight["flight_number"], flight["seats"]) for flight in flights] == [("FB500", 12)]


def test_importing_twice_does_not_add_the_flight_again(admin, records, airline):
    airline({})
    admin.post("/api/flights/import")
    second = admin.post("/api/flights/import").json()
    assert second["imported"] == 0
    assert "already exists" in second["rejected"][0]["reason"]
    assert len(admin.get("/api/flights").json()) == 1


def test_no_flight_changes_when_the_airline_does_not_respond(admin, records, airline):
    # The data file was not written, so the simulated airline system is unavailable.
    assert admin.post("/api/flights/import").status_code == 503
    assert admin.get("/api/flights").json() == []


def test_sample_data_of_the_project_can_be_imported(admin, db_path, monkeypatch):
    from src import load_sample_data

    monkeypatch.setenv("FLIGHT_DB", db_path)
    load_sample_data.main()
    load_sample_data.main()
    result = admin.post("/api/flights/import").json()
    assert result["imported"] == 6
    assert [item["flight_number"] for item in result["rejected"]] == ["FB901", "FB902"]
