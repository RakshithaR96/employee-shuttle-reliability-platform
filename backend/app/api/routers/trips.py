from datetime import date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select

from app.api.deps import DbSession
from app.core.clock import utc_now
from app.models.enums import TripStatus
from app.models.trip import Trip, TripEvent
from app.schemas.trip import (
    ArrivalCheck,
    TripCancellation,
    TripCompletion,
    TripCreate,
    TripEventResponse,
    TripGenerate,
    TripResponse,
)
from app.services import trips as service

router = APIRouter(prefix="/trips", tags=["Trips"])

Now = Annotated[datetime, Depends(utc_now)]

_ERROR_STATUS: dict[type[service.TripError], int] = {
    service.TripNotFoundError: status.HTTP_404_NOT_FOUND,
    service.ScheduleUnavailableError: status.HTTP_422_UNPROCESSABLE_CONTENT,
    service.DuplicateTripError: status.HTTP_409_CONFLICT,
    service.InvalidTransitionError: status.HTTP_409_CONFLICT,
    service.OutsideGeofenceError: status.HTTP_422_UNPROCESSABLE_CONTENT,
    service.DepartureTooEarlyError: status.HTTP_409_CONFLICT,
    service.PassengerCountError: status.HTTP_422_UNPROCESSABLE_CONTENT,
}


def _http_error(exc: service.TripError) -> HTTPException:
    return HTTPException(status_code=_ERROR_STATUS[type(exc)], detail=str(exc))


@router.post("", response_model=TripResponse, status_code=status.HTTP_201_CREATED)
def create_trip(payload: TripCreate, db: DbSession) -> Trip:
    try:
        return service.create_trip(db, payload.schedule_id, payload.service_date)
    except service.TripError as exc:
        raise _http_error(exc) from exc


@router.post(
    "/generate",
    response_model=list[TripResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Create the day's trips for all active schedules",
)
def generate_trips(payload: TripGenerate, db: DbSession) -> list[Trip]:
    return service.generate_trips(db, payload.service_date)


@router.get("", response_model=list[TripResponse])
def list_trips(
    db: DbSession,
    service_date: date | None = None,
    trip_status: Annotated[TripStatus | None, Query(alias="status")] = None,
    schedule_id: int | None = None,
) -> list[Trip]:
    statement = select(Trip).order_by(Trip.service_date, Trip.id)
    if service_date is not None:
        statement = statement.where(Trip.service_date == service_date)
    if trip_status is not None:
        statement = statement.where(Trip.status == trip_status)
    if schedule_id is not None:
        statement = statement.where(Trip.schedule_id == schedule_id)
    return list(db.scalars(statement).all())


@router.get("/{trip_id}", response_model=TripResponse)
def get_trip(trip_id: int, db: DbSession) -> Trip:
    try:
        return service.get_trip(db, trip_id)
    except service.TripError as exc:
        raise _http_error(exc) from exc


@router.get("/{trip_id}/events", response_model=list[TripEventResponse])
def list_trip_events(trip_id: int, db: DbSession) -> list[TripEvent]:
    try:
        return service.list_events(db, trip_id)
    except service.TripError as exc:
        raise _http_error(exc) from exc


@router.post("/{trip_id}/check-in", response_model=TripResponse)
def check_in(trip_id: int, db: DbSession, now: Now) -> Trip:
    try:
        return service.check_in(db, trip_id, now)
    except service.TripError as exc:
        raise _http_error(exc) from exc


@router.post(
    "/{trip_id}/arrive",
    response_model=TripResponse,
    summary="Mark arrival with a one-time geofence check",
)
def arrive(trip_id: int, payload: ArrivalCheck, db: DbSession, now: Now) -> Trip:
    try:
        return service.arrive(db, trip_id, payload.latitude, payload.longitude, now)
    except service.TripError as exc:
        raise _http_error(exc) from exc


@router.post("/{trip_id}/depart", response_model=TripResponse)
def depart(trip_id: int, db: DbSession, now: Now) -> Trip:
    try:
        return service.depart(db, trip_id, now)
    except service.TripError as exc:
        raise _http_error(exc) from exc


@router.post("/{trip_id}/complete", response_model=TripResponse)
def complete(
    trip_id: int, db: DbSession, now: Now, payload: TripCompletion | None = None
) -> Trip:
    count = payload.passenger_count if payload else None
    try:
        return service.complete(db, trip_id, now, count)
    except service.TripError as exc:
        raise _http_error(exc) from exc


@router.post("/{trip_id}/cancel", response_model=TripResponse)
def cancel(
    trip_id: int, db: DbSession, now: Now, payload: TripCancellation | None = None
) -> Trip:
    reason = payload.reason if payload else None
    try:
        return service.cancel(db, trip_id, now, reason)
    except service.TripError as exc:
        raise _http_error(exc) from exc
