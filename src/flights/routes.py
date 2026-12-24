"""HTTP endpoints for flight administration. All of them require the Airline Administrator role (NFR-04)."""

from collections.abc import Iterator
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..auth.access import Database, require_role
from ..auth.service import ADMIN
from . import airline_data, service
from .models import AircraftInput, AirportInput, FlightChanges, NewFlight


def rule_errors() -> Iterator[None]:
    """Turns the errors of the service into HTTP answers for every route in this file."""
    try:
        yield
    except service.NotFound:
        raise HTTPException(404, "This record does not exist. Refresh the page.")
    except service.RuleBroken as error:
        raise HTTPException(409, str(error))
    except airline_data.AirlineUnavailable:
        raise HTTPException(503, "The airline system did not respond. No flight was changed.")


router = APIRouter(prefix="/api", dependencies=[Depends(require_role(ADMIN)), Depends(rule_errors)])


class AirportView(AirportInput):
    id: int


class AircraftView(AircraftInput):
    id: int


class FlightView(BaseModel):
    id: int
    flight_number: str
    origin_id: int
    origin: str
    destination_id: int
    destination: str
    aircraft_id: int
    aircraft: str
    seats: int
    departure_time: str
    arrival_time: str
    price: Decimal
    status: str


class Rejection(BaseModel):
    flight_number: str
    reason: str


class ImportResult(BaseModel):
    imported: int
    rejected: list[Rejection]


def flight_view(flight) -> FlightView:
    values = dict(flight)
    price = (Decimal(values.pop("price_fils")) / 1000).quantize(Decimal("0.001"))
    return FlightView(**values, price=price)


@router.get("/airports")
def list_airports(db: Database) -> list[AirportView]:
    return [AirportView(**airport) for airport in service.list_airports(db)]


@router.post("/airports", status_code=201)
def create_airport(airport: AirportInput, db: Database) -> AirportView:
    return AirportView(**service.create_airport(db, airport))


@router.put("/airports/{airport_id}")
def update_airport(airport_id: int, airport: AirportInput, db: Database) -> AirportView:
    return AirportView(**service.update_airport(db, airport_id, airport))


@router.delete("/airports/{airport_id}", status_code=204)
def delete_airport(airport_id: int, db: Database) -> None:
    service.delete_airport(db, airport_id)


@router.get("/aircraft")
def list_aircraft(db: Database) -> list[AircraftView]:
    return [AircraftView(**aircraft) for aircraft in service.list_aircraft(db)]


@router.post("/aircraft", status_code=201)
def create_aircraft(aircraft: AircraftInput, db: Database) -> AircraftView:
    return AircraftView(**service.create_aircraft(db, aircraft))


@router.put("/aircraft/{aircraft_id}")
def update_aircraft(aircraft_id: int, aircraft: AircraftInput, db: Database) -> AircraftView:
    return AircraftView(**service.update_aircraft(db, aircraft_id, aircraft))


@router.delete("/aircraft/{aircraft_id}", status_code=204)
def delete_aircraft(aircraft_id: int, db: Database) -> None:
    service.delete_aircraft(db, aircraft_id)


@router.get("/flights")
def list_flights(db: Database) -> list[FlightView]:
    return [flight_view(flight) for flight in service.list_flights(db)]


@router.post("/flights", status_code=201)
def create_flight(flight: NewFlight, db: Database) -> FlightView:
    return flight_view(service.create_flight(db, flight))


@router.put("/flights/{flight_id}")
def update_flight(flight_id: int, flight: FlightChanges, db: Database) -> FlightView:
    return flight_view(service.update_flight(db, flight_id, flight))


@router.delete("/flights/{flight_id}", status_code=204)
def delete_flight(flight_id: int, db: Database) -> None:
    service.delete_flight(db, flight_id)


@router.post("/flights/import")
def import_flights(db: Database) -> ImportResult:
    return ImportResult(**airline_data.import_flights(db))
