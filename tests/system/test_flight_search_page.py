"""System tests: flight search in a real browser (FR-04, FR-05, NFR-02).

They need Playwright (pip install playwright) and Google Chrome, and are skipped without them.
"""

import threading
import time
from datetime import datetime, timedelta, timezone

import pytest
import uvicorn

from src.auth import service as accounts
from src.flights import service as flights
from src.flights.models import AircraftInput, AirportInput
from src.main import create_app

playwright_api = pytest.importorskip("playwright.sync_api")

PASSWORD = "test-password-1"
FLIGHTS = 1000
SEATS = 150
TRAVEL_DATE = str(datetime.now(timezone.utc).date() + timedelta(days=30))


@pytest.fixture
def many_flights(db):
    """1,000 flights with their seats, all on one route and date, which is the slowest case for one search."""
    accounts.register_customer(db, "Lina", "lina@example.com", PASSWORD)
    origin = flights.create_airport(db, AirportInput(code="AMM", city="Amman"))["id"]
    destination = flights.create_airport(db, AirportInput(code="DXB", city="Dubai"))["id"]
    aircraft = AircraftInput(registration="FB-1", model="Airbus A320", capacity=SEATS)
    aircraft_id = flights.create_aircraft(db, aircraft)["id"]
    start = datetime.fromisoformat(TRAVEL_DATE)
    rows = []
    for index in range(FLIGHTS):
        departure = start + timedelta(minutes=index)
        times = [moment.strftime("%Y-%m-%dT%H:%MZ") for moment in (departure, departure + timedelta(hours=3))]
        rows.append((index + 1, f"FB{index}", origin, destination, aircraft_id, *times, 50_000 + index))
    seats = [(flight[0], number) for flight in rows for number in flights.seat_numbers(SEATS)]
    with db:
        db.executemany(
            """INSERT INTO flights (id, flight_number, origin_id, destination_id, aircraft_id,
                                    departure_time, arrival_time, price_fils)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            rows,
        )
        db.executemany("INSERT INTO seats (flight_id, seat_number) VALUES (?, ?)", seats)


@pytest.fixture
def address(db_path):
    server = uvicorn.Server(uvicorn.Config(create_app(db_path), port=0, log_level="warning"))
    thread = threading.Thread(target=server.run)
    thread.start()
    while not server.started:
        assert thread.is_alive(), "The server did not start."
        time.sleep(0.05)
    yield f"http://127.0.0.1:{server.servers[0].sockets[0].getsockname()[1]}"
    server.should_exit = True
    thread.join()


@pytest.fixture
def page(address):
    with playwright_api.sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(channel="chrome")
        except playwright_api.Error as error:
            pytest.skip(f"Google Chrome is not available: {error}")
        page = browser.new_page()
        page.goto(address)
        yield page
        browser.close()


def test_customer_searches_filters_and_sorts_within_three_seconds(many_flights, page):
    login = page.locator("#login")
    login.get_by_label("Email").fill("lina@example.com")
    login.get_by_label("Password").fill(PASSWORD)
    login.get_by_role("button").click()
    form = page.locator("#search-form")
    form.locator("[name=origin_id]").select_option(label="Amman (AMM)")
    form.locator("[name=destination_id]").select_option(label="Dubai (DXB)")
    form.get_by_label("Travel date").fill(TRAVEL_DATE)

    cards = page.locator("#found .flight")
    started = time.perf_counter()
    form.get_by_role("button", name="Search").click()
    cards.nth(FLIGHTS - 1).wait_for()
    seconds = time.perf_counter() - started
    print(f"{FLIGHTS} flights were displayed after {seconds:.2f} seconds.")
    assert seconds < 3

    filters = page.locator("#filter-form")
    filters.get_by_label("Maximum price").fill("50.004")
    filters.get_by_label("Sort by").select_option("price_high")
    playwright_api.expect(page.locator("#result-text")).to_have_text("Flights found: 5")
    playwright_api.expect(cards.first).to_contain_text("JOD 50.004")
    filters.get_by_label("Maximum price").fill("1")
    filters.get_by_label("Maximum price").press("Enter")
    playwright_api.expect(page.locator("#result-text")).to_contain_text("No flights match these filters.")
