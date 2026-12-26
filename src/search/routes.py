"""HTTP endpoints for flight search. All of them require a logged-in customer."""

from datetime import datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from ..auth.access import Database, require_role
from ..auth.service import CUSTOMER
from ..flights.models import price_in_jod
from ..flights.service import list_airports
from . import service
from .models import FlightSearch

router = APIRouter(prefix="/api/search", dependencies=[Depends(require_role(CUSTOMER))])


class AirportOption(BaseModel):
    id: int
    code: str
    city: str


class FoundFlight(BaseModel):
    id: int
    flight_number: str
    origin: str
    origin_city: str
    destination: str
    destination_city: str
    departure_time: str
    arrival_time: str
    duration_minutes: int
    aircraft_model: str
    price: Decimal
    status: str
    available_seats: int


class SearchResult(BaseModel):
    flights: list[FoundFlight]
    message: str | None


def minutes_between(start: str, end: str) -> int:
    first, last = (datetime.strptime(time, "%Y-%m-%dT%H:%MZ") for time in (start, end))
    return int((last - first).total_seconds() // 60)


def found_flight(flight) -> FoundFlight:
    values = dict(flight)
    price = price_in_jod(values.pop("price_fils"))
    duration = minutes_between(flight["departure_time"], flight["arrival_time"])
    return FoundFlight(**values, price=price, duration_minutes=duration)


@router.get("/airports")
def airport_options(db: Database) -> list[AirportOption]:
    return [AirportOption(**airport) for airport in list_airports(db)]


@router.get("/flights")
def search_flights(search: Annotated[FlightSearch, Query()], db: Database) -> SearchResult:
    try:
        flights, message = service.find_flights(db, search)
    except service.InvalidSearch as error:
        raise HTTPException(422, str(error))
    return SearchResult(flights=[found_flight(flight) for flight in flights], message=message)
