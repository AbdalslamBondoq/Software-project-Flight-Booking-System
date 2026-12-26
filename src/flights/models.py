"""Input rules for airports, aircraft, and flights.

The web routes and the airline import use the same models, so an imported flight
is checked in the same way as a flight entered by hand (UC-15).
"""

from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints


def _code(pattern: str):
    return Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, pattern=pattern)]


Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
AirportCode = _code(r"^[A-Za-z]{3}$")
Registration = _code(r"^[A-Za-z0-9-]{2,10}$")
# An airline code with at least one letter, then one to four digits: FB101, 5W7051.
FlightNumber = _code(r"^([A-Za-z][A-Za-z0-9]|[0-9][A-Za-z])[0-9]{1,4}$")


def price_in_jod(price_fils: int) -> Decimal:
    return (Decimal(price_fils) / 1000).quantize(Decimal("0.001"))


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AirportInput(_Input):
    code: AirportCode
    city: Text


class AircraftInput(_Input):
    registration: Registration
    model: Text
    capacity: Annotated[int, Field(ge=1, le=600)]


class NewFlight(_Input):
    flight_number: FlightNumber
    origin_id: int
    destination_id: int
    aircraft_id: int
    # The time zone is required, because times are stored in UTC.
    departure_time: AwareDatetime
    arrival_time: AwareDatetime
    price: Annotated[Decimal, Field(gt=0, max_digits=8, decimal_places=3)]


class FlightChanges(NewFlight):
    status: Literal["SCHEDULED", "DELAYED", "CANCELLED"]
