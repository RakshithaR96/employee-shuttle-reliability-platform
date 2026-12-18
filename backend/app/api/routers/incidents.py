from datetime import date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import DbSession
from app.core.clock import utc_now
from app.models.enums import IncidentStatus
from app.schemas.incident import IncidentCreate, IncidentResolve, IncidentResponse
from app.services import incidents as service
from app.services.trips import TripNotFoundError

router = APIRouter(tags=["Incidents"])

Now = Annotated[datetime, Depends(utc_now)]

_ERROR_STATUS: dict[type[Exception], int] = {
    TripNotFoundError: status.HTTP_404_NOT_FOUND,
    service.EmployeeNotFoundError: status.HTTP_404_NOT_FOUND,
    service.IncidentNotFoundError: status.HTTP_404_NOT_FOUND,
    service.NotARiderError: status.HTTP_403_FORBIDDEN,
    service.DuplicateIncidentError: status.HTTP_409_CONFLICT,
    service.AlreadyResolvedError: status.HTTP_409_CONFLICT,
}


def _http_error(exc: Exception) -> HTTPException:
    return HTTPException(status_code=_ERROR_STATUS[type(exc)], detail=str(exc))


@router.post(
    "/trips/{trip_id}/incidents",
    response_model=IncidentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="An employee reports a problem with a trip on their route",
)
def report_incident(
    trip_id: int, payload: IncidentCreate, db: DbSession, now: Now
) -> IncidentResponse:
    try:
        view = service.report(
            db, trip_id, payload.employee_id, payload.category, payload.description, now
        )
    except (service.IncidentError, TripNotFoundError) as exc:
        raise _http_error(exc) from exc
    return IncidentResponse.from_view(view)


@router.get(
    "/incidents",
    response_model=list[IncidentResponse],
    summary="Reported incidents, newest first",
)
def list_incidents(
    db: DbSession,
    service_date: date | None = None,
    incident_status: Annotated[IncidentStatus | None, Query(alias="status")] = None,
    employee_id: int | None = None,
    trip_id: int | None = None,
) -> list[IncidentResponse]:
    views = service.list_incidents(
        db, service_date, incident_status, employee_id, trip_id
    )
    return [IncidentResponse.from_view(v) for v in views]


@router.post(
    "/incidents/{incident_id}/resolve",
    response_model=IncidentResponse,
    summary="HR resolves an incident; the reporting employee is notified",
)
def resolve_incident(
    incident_id: int, db: DbSession, now: Now, payload: IncidentResolve | None = None
) -> IncidentResponse:
    try:
        view = service.resolve(db, incident_id, payload.note if payload else None, now)
    except service.IncidentError as exc:
        raise _http_error(exc) from exc
    return IncidentResponse.from_view(view)
