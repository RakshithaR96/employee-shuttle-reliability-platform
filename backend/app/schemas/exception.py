import json
from datetime import date, datetime

from pydantic import BaseModel

from app.models.enums import EventType, Severity
from app.services.exceptions import TripException


class ExceptionEvaluate(BaseModel):
    """Service date to evaluate; defaults to today in the service timezone."""

    service_date: date | None = None


class ExceptionResponse(BaseModel):
    id: int
    trip_id: int
    schedule_id: int
    service_date: date
    type: EventType
    severity: Severity
    occurred_at: datetime
    details: dict[str, object] | None

    @classmethod
    def from_exception(cls, item: TripException) -> "ExceptionResponse":
        event = item.event
        return cls(
            id=event.id,
            trip_id=event.trip_id,
            schedule_id=item.schedule_id,
            service_date=item.service_date,
            type=EventType(event.event_type),
            severity=item.severity,
            occurred_at=event.occurred_at,
            details=json.loads(event.metadata_json) if event.metadata_json else None,
        )
