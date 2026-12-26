"""HTTP endpoints for flight search. All of them require a logged-in customer."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ..auth.access import Database, require_role
from ..auth.service import CUSTOMER
from ..flights.service import list_airports

router = APIRouter(prefix="/api/search", dependencies=[Depends(require_role(CUSTOMER))])


class AirportOption(BaseModel):
    id: int
    code: str
    city: str


@router.get("/airports")
def airport_options(db: Database) -> list[AirportOption]:
    return [AirportOption(**airport) for airport in list_airports(db)]
