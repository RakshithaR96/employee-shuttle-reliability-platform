"""Incidents employees report about their trips, and HR resolving them."""

from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.employee import Employee
from app.models.enums import EventType, IncidentCategory, IncidentStatus
from app.models.incident import Incident
from app.models.schedule import Schedule
from app.models.subscription import RouteSubscription
from app.models.trip import Trip
from app.services.trips import get_trip, record_event


class IncidentError(Exception):
    """Base class for incident domain errors."""


class EmployeeNotFoundError(IncidentError):
    pass


class IncidentNotFoundError(IncidentError):
    pass


class NotARiderError(IncidentError):
    pass


class DuplicateIncidentError(IncidentError):
    pass


class AlreadyResolvedError(IncidentError):
    pass


@dataclass(frozen=True)
class IncidentView:
    incident: Incident
    employee_name: str
    service_date: date


def report(
    db: Session,
    trip_id: int,
    employee_id: int,
    category: IncidentCategory,
    description: str | None,
    now: datetime,
) -> IncidentView:
    trip = get_trip(db, trip_id)
    employee = db.get(Employee, employee_id)
    if employee is None or not employee.is_active:
        raise EmployeeNotFoundError("Employee not found.")

    schedule = db.get(Schedule, trip.schedule_id)
    assert schedule is not None
    rides_route = db.scalar(
        select(RouteSubscription.id).where(
            RouteSubscription.route_id == schedule.route_id,
            RouteSubscription.employee_id == employee_id,
        )
    )
    if rides_route is None:
        raise NotARiderError("Only riders of this trip's route can report on it.")

    incident = Incident(
        trip_id=trip.id,
        employee_id=employee_id,
        category=category,
        description=description or None,
        status=IncidentStatus.OPEN,
        created_at=now,
    )
    db.add(incident)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise DuplicateIncidentError(
            "You have already reported this problem for this trip."
        ) from exc

    record_event(
        db,
        trip,
        EventType.ISSUE_REPORTED,
        now,
        metadata={
            "incident_id": incident.id,
            "category": str(category),
            "description": description or None,
        },
    )
    db.commit()
    db.refresh(incident)
    return IncidentView(incident, employee.name, trip.service_date)


def resolve(
    db: Session, incident_id: int, note: str | None, now: datetime
) -> IncidentView:
    incident = db.get(Incident, incident_id)
    if incident is None:
        raise IncidentNotFoundError("Incident not found.")
    if incident.status == IncidentStatus.RESOLVED:
        raise AlreadyResolvedError("This incident is already resolved.")

    incident.status = IncidentStatus.RESOLVED
    incident.resolved_at = now
    incident.resolution_note = note or None
    trip = get_trip(db, incident.trip_id)
    record_event(
        db,
        trip,
        EventType.INCIDENT_RESOLVED,
        now,
        metadata={
            "incident_id": incident.id,
            "category": incident.category,
            "employee_id": incident.employee_id,
            "note": note or None,
        },
    )
    db.commit()
    db.refresh(incident)
    employee = db.get(Employee, incident.employee_id)
    return IncidentView(incident, employee.name if employee else "", trip.service_date)


def list_incidents(
    db: Session,
    service_date: date | None = None,
    status: IncidentStatus | None = None,
    employee_id: int | None = None,
    trip_id: int | None = None,
) -> list[IncidentView]:
    """Newest first."""
    statement = (
        select(Incident, Employee.name, Trip.service_date)
        .join(Employee, Incident.employee_id == Employee.id)
        .join(Trip, Incident.trip_id == Trip.id)
        .order_by(Incident.created_at.desc(), Incident.id.desc())
    )
    if service_date is not None:
        statement = statement.where(Trip.service_date == service_date)
    if status is not None:
        statement = statement.where(Incident.status == status)
    if employee_id is not None:
        statement = statement.where(Incident.employee_id == employee_id)
    if trip_id is not None:
        statement = statement.where(Incident.trip_id == trip_id)
    return [IncidentView(i, name, d) for i, name, d in db.execute(statement).all()]
