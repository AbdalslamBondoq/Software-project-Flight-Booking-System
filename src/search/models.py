"""Input rules for a flight search (FR-04) and its filters (FR-05)."""

from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

TimeOfDay = Annotated[str, StringConstraints(pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")]


class FlightSearch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    origin_id: int
    destination_id: int
    travel_date: date
    max_price: Annotated[Decimal, Field(gt=0, max_digits=8, decimal_places=3)] | None = None
    from_time: TimeOfDay = "00:00"
    to_time: TimeOfDay = "23:59"
    sort: Literal["departure", "price_low", "price_high"] = "departure"
