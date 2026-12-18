from datetime import date, datetime

from pydantic import BaseModel, Field

from app.models.enums import IncidentCategory, IncidentStatus
from app.services.incidents import IncidentView


class IncidentCreate(BaseModel):
    employee_id: int = Field(gt=0)
    category: IncidentCategory
    description: str | None = Field(default=None, max_length=500)


class IncidentResolve(BaseModel):
    note: str | None = Field(default=None, max_length=500)


class IncidentResponse(BaseModel):
    id: int
    trip_id: int
    service_date: date
    employee_id: int
    employee_name: str
    category: IncidentCategory
    description: str | None
    status: IncidentStatus
    created_at: datetime
    resolved_at: datetime | None
    resolution_note: str | None

    @classmethod
    def from_view(cls, view: IncidentView) -> "IncidentResponse":
        i = view.incident
        return cls(
            id=i.id,
            trip_id=i.trip_id,
            service_date=view.service_date,
            employee_id=i.employee_id,
            employee_name=view.employee_name,
            category=IncidentCategory(i.category),
            description=i.description,
            status=IncidentStatus(i.status),
            created_at=i.created_at,
            resolved_at=i.resolved_at,
            resolution_note=i.resolution_note,
        )
