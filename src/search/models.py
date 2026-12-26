"""Input rules for a flight search (FR-04)."""

from datetime import date

from pydantic import BaseModel, ConfigDict

class FlightSearch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    origin_id: int
    destination_id: int
    travel_date: date
