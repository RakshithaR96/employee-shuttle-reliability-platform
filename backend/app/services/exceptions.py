"""Reliability rules: detect trip exceptions and record them for HR.

`evaluate` is a sweep over one service date. It is meant to be run often
(e.g. every minute by a scheduler) and is safe to repeat: each rule fires at
most once per trip, and every exception is stored as a `TripEvent` so it
joins the trip's audit trail.

All rules are relative to the schedule's planned departure D:

    D - late_checkin_threshold     no check-in or arrival yet   -> missing_check_in
    D + grace                      not arrived yet              -> delay_detected
    arrival > D + grace                                         -> late_arrival
    D + missed_pickup_after        still not arrived            -> missed_pickup
                                                                   (trip becomes missed)
    departure + completion_timeout still not completed          -> trip_not_completed

Early departure attempts (recorded by the trip lifecycle) and employee
incident reports (services/incidents.py) are listed here alongside the
rule-based exceptions.
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import settings
from app.models.enums import EXCEPTION_EVENT_TYPES, EventType, Severity, TripStatus
from app.models.schedule import Schedule
from app.models.trip import Trip, TripEvent
from app.services.trips import (
    as_utc,
    record_event,
    scheduled_departure_at,
    to_minutes,
)

SEVERITY: dict[str, Severity] = {
    EventType.MISSING_CHECK_IN: Severity.WARNING,
    EventType.DELAY_DETECTED: Severity.WARNING,
    EventType.LATE_ARRIVAL: Severity.WARNING,
    EventType.MISSED_PICKUP: Severity.ALERT,
    EventType.TRIP_NOT_COMPLETED: Severity.ALERT,
    EventType.EARLY_DEPARTURE_ATTEMPT: Severity.ALERT,
    EventType.ISSUE_REPORTED: Severity.WARNING,
}

NOT_YET_ARRIVED = {TripStatus.SCHEDULED, TripStatus.DRIVER_CHECKED_IN}


@dataclass(frozen=True)
class TripException:
    event: TripEvent
    schedule_id: int
    service_date: date

    @property
    def severity(self) -> Severity:
        return SEVERITY[self.event.event_type]


def _raised_types(db: Session, trip_id: int) -> set[str]:
    statement = select(TripEvent.event_type).where(
        TripEvent.trip_id == trip_id,
        TripEvent.event_type.in_(EXCEPTION_EVENT_TYPES),
    )
    return set(db.scalars(statement))


def _evaluate_trip(
    db: Session, trip: Trip, schedule: Schedule, now: datetime
) -> list[TripEvent]:
    departure_at = scheduled_departure_at(schedule, trip.service_date)
    raised = _raised_types(db, trip.id)
    new: list[TripEvent] = []

    def fire(event_type: EventType, details: dict[str, object]) -> None:
        if event_type not in raised:
            new.append(record_event(db, trip, event_type, now, metadata=details))
            raised.add(event_type)

    # Missed pickup first: once it fires, the earlier warnings add nothing.
    missed_at = departure_at + timedelta(minutes=settings.MISSED_PICKUP_AFTER_MINUTES)
    if trip.status in NOT_YET_ARRIVED and now >= missed_at:
        fire(
            EventType.MISSED_PICKUP,
            {
                "previous_status": str(trip.status),
                "minutes_after_departure": to_minutes(now - departure_at),
            },
        )
        trip.status = TripStatus.MISSED
        raised.update({EventType.MISSING_CHECK_IN, EventType.DELAY_DETECTED})

    checkin_due = departure_at - timedelta(
        minutes=schedule.late_checkin_threshold_minutes
    )
    if trip.status == TripStatus.SCHEDULED and now >= checkin_due:
        fire(
            EventType.MISSING_CHECK_IN,
            {"minutes_to_departure": to_minutes(departure_at - now)},
        )

    late_after = departure_at + timedelta(minutes=settings.LATE_ARRIVAL_GRACE_MINUTES)
    if trip.status in NOT_YET_ARRIVED and now > late_after:
        fire(
            EventType.DELAY_DETECTED,
            {"minutes_after_departure": to_minutes(now - departure_at)},
        )

    if trip.actual_arrival_at is not None:
        arrived_at = as_utc(trip.actual_arrival_at)
        if arrived_at > late_after:
            fire(
                EventType.LATE_ARRIVAL,
                {"minutes_late": to_minutes(arrived_at - departure_at)},
            )

    if trip.status == TripStatus.DEPARTED and trip.actual_departure_at is not None:
        departed_at = as_utc(trip.actual_departure_at)
        timeout = timedelta(minutes=settings.TRIP_COMPLETION_TIMEOUT_MINUTES)
        if now >= departed_at + timeout:
            fire(
                EventType.TRIP_NOT_COMPLETED,
                {"minutes_since_departure": to_minutes(now - departed_at)},
            )

    return new


def evaluate(db: Session, service_date: date, now: datetime) -> list[TripException]:
    """Apply every rule to the day's trips; return only newly raised exceptions."""
    rows = db.execute(
        select(Trip, Schedule)
        .join(Schedule, Trip.schedule_id == Schedule.id)
        .where(
            Trip.service_date == service_date,
            Trip.status != TripStatus.CANCELLED,
        )
        .order_by(Schedule.scheduled_departure, Trip.id)
    ).all()

    raised: list[TripException] = []
    for trip, schedule in rows:
        for event in _evaluate_trip(db, trip, schedule, now):
            raised.append(TripException(event, schedule.id, trip.service_date))

    db.commit()
    for item in raised:
        db.refresh(item.event)
    return raised


def list_exceptions(
    db: Session,
    service_date: date | None = None,
    severity: Severity | None = None,
    event_type: EventType | None = None,
) -> list[TripException]:
    """Exceptions for HR, newest first."""
    types = {t for t, s in SEVERITY.items() if severity is None or s == severity}
    if event_type is not None:
        types &= {event_type}

    statement = (
        select(TripEvent, Trip)
        .join(Trip, TripEvent.trip_id == Trip.id)
        .where(TripEvent.event_type.in_(types))
        .order_by(TripEvent.occurred_at.desc(), TripEvent.id.desc())
    )
    if service_date is not None:
        statement = statement.where(Trip.service_date == service_date)

    return [
        TripException(event, trip.schedule_id, trip.service_date)
        for event, trip in db.execute(statement).all()
    ]
