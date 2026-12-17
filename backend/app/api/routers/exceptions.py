from datetime import date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import DbSession
from app.core.clock import utc_now
from app.core.settings import SERVICE_TIMEZONE
from app.models.enums import EventType, Severity
from app.schemas.exception import ExceptionEvaluate, ExceptionResponse
from app.services import exceptions as service

router = APIRouter(prefix="/exceptions", tags=["Exceptions"])

Now = Annotated[datetime, Depends(utc_now)]


@router.post(
    "/evaluate",
    response_model=list[ExceptionResponse],
    status_code=status.HTTP_200_OK,
    summary="Run the reliability rules and return newly raised exceptions",
)
def evaluate(
    db: DbSession, now: Now, payload: ExceptionEvaluate | None = None
) -> list[ExceptionResponse]:
    service_date = payload.service_date if payload else None
    if service_date is None:
        service_date = now.astimezone(SERVICE_TIMEZONE).date()
    raised = service.evaluate(db, service_date, now)
    return [ExceptionResponse.from_exception(item) for item in raised]


@router.get(
    "",
    response_model=list[ExceptionResponse],
    summary="Trip exceptions for HR, newest first",
)
def list_exceptions(
    db: DbSession,
    service_date: date | None = None,
    severity: Severity | None = None,
    event_type: Annotated[EventType | None, Query(alias="type")] = None,
) -> list[ExceptionResponse]:
    items = service.list_exceptions(db, service_date, severity, event_type)
    return [ExceptionResponse.from_exception(item) for item in items]
