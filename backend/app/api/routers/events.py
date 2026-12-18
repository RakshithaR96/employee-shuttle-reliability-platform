from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import DbSession
from app.models.trip import TripEvent
from app.schemas.trip import TripEventResponse
from app.services import trips as service

router = APIRouter(prefix="/events", tags=["Events"])


@router.get(
    "",
    response_model=list[TripEventResponse],
    summary="Activity log: every trip event on a service date, newest first",
)
def list_events(
    db: DbSession,
    service_date: date,
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
) -> list[TripEvent]:
    return service.list_events_for_date(db, service_date, limit)
