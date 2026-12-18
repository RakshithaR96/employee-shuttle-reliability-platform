"""Trip lifecycle: creation, state transitions and the event audit trail.

Privacy: location is accepted only on the arrival event, checked once against
the pickup geofence, and stored only when the check passes. There is no
continuous tracking.

    scheduled ──check_in──▶ driver_checked_in ──arrive──▶ arrived
        │                         │                          │
        └────────arrive───────────┼─────────────▶            │
                                                             ▼
    cancelled ◀──cancel── (scheduled / checked_in / arrived)  depart
                                                             │
                                completed ◀──complete── departed
"""

import json
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.settings import SERVICE_TIMEZONE
from app.models.cab import Cab
from app.models.enums import EventType, TripDirection, TripStatus
from app.models.route import Route
from app.models.schedule import Schedule
from app.models.trip import Trip, TripEvent
from app.services.geo import distance_meters
from app.services.notifications import notify


class TripError(Exception):
    """Base class for trip domain errors."""


class TripNotFoundError(TripError):
    pass


class ScheduleUnavailableError(TripError):
    pass


class DuplicateTripError(TripError):
    pass


class InvalidTransitionError(TripError):
    pass


class OutsideGeofenceError(TripError):
    pass


class DepartureTooEarlyError(TripError):
    pass


class PassengerCountError(TripError):
    pass


CANCELLABLE = {TripStatus.SCHEDULED, TripStatus.DRIVER_CHECKED_IN, TripStatus.ARRIVED}


@dataclass(frozen=True)
class PickupPoint:
    name: str
    latitude: float
    longitude: float
    radius_meters: int


# ---------------------------------------------------------------- helpers


def get_trip(db: Session, trip_id: int) -> Trip:
    trip = db.get(Trip, trip_id)
    if trip is None:
        raise TripNotFoundError(f"Trip {trip_id} not found.")
    return trip


def _schedule_for(db: Session, trip: Trip) -> Schedule:
    schedule = db.get(Schedule, trip.schedule_id)
    assert schedule is not None  # enforced by the foreign key
    return schedule


def pickup_point(route: Route, direction: str) -> PickupPoint:
    """Where the cab picks people up for this direction of travel."""
    if direction == TripDirection.OFFICE_TO_METRO:
        return PickupPoint(
            route.destination_name,
            route.destination_latitude,
            route.destination_longitude,
            route.geofence_radius_meters,
        )
    return PickupPoint(
        route.pickup_name,
        route.pickup_latitude,
        route.pickup_longitude,
        route.geofence_radius_meters,
    )


def scheduled_departure_at(schedule: Schedule, service_date: date) -> datetime:
    """The planned departure as an aware datetime in the service timezone."""
    return datetime.combine(
        service_date, schedule.scheduled_departure, tzinfo=SERVICE_TIMEZONE
    )


def _require_status(trip: Trip, allowed: set[TripStatus], action: str) -> None:
    if trip.status not in allowed:
        expected = ", ".join(sorted(allowed))
        raise InvalidTransitionError(
            f"Cannot {action} a trip that is '{trip.status}' (expected: {expected})."
        )


def record_event(
    db: Session,
    trip: Trip,
    event_type: EventType,
    now: datetime,
    *,
    latitude: float | None = None,
    longitude: float | None = None,
    location_verified: bool = False,
    metadata: dict[str, object] | None = None,
) -> TripEvent:
    event = TripEvent(
        trip_id=trip.id,
        event_type=event_type,
        occurred_at=now,
        latitude=latitude,
        longitude=longitude,
        location_verified=location_verified,
        metadata_json=json.dumps(metadata) if metadata else None,
    )
    db.add(event)
    db.flush()  # notifications reference the event's id
    notify(db, trip, event, metadata)
    return event


def to_minutes(delta: timedelta) -> float:
    return round(delta.total_seconds() / 60, 1)


def as_utc(value: datetime) -> datetime:
    """Stored timestamps are UTC; SQLite hands them back without a timezone."""
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


# ---------------------------------------------------------------- creation


def create_trip(db: Session, schedule_id: int, service_date: date) -> Trip:
    schedule = db.get(Schedule, schedule_id)
    if schedule is None:
        raise ScheduleUnavailableError(f"Schedule {schedule_id} does not exist.")
    if not schedule.is_active:
        raise ScheduleUnavailableError(f"Schedule {schedule_id} is inactive.")

    trip = Trip(schedule_id=schedule_id, service_date=service_date)
    db.add(trip)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DuplicateTripError(
            f"A trip for schedule {schedule_id} on {service_date} already exists."
        ) from exc
    db.refresh(trip)
    return trip


def generate_trips(db: Session, service_date: date) -> list[Trip]:
    """Create the day's trip for every active schedule. Safe to run repeatedly."""
    existing = set(
        db.scalars(select(Trip.schedule_id).where(Trip.service_date == service_date))
    )
    schedules = db.scalars(
        select(Schedule)
        .where(Schedule.is_active.is_(True))
        .order_by(Schedule.scheduled_departure, Schedule.id)
    ).all()

    created = [
        Trip(schedule_id=s.id, service_date=service_date)
        for s in schedules
        if s.id not in existing
    ]
    db.add_all(created)
    db.commit()
    for trip in created:
        db.refresh(trip)
    return created


# ---------------------------------------------------------------- transitions


def check_in(db: Session, trip_id: int, now: datetime) -> Trip:
    trip = get_trip(db, trip_id)
    _require_status(trip, {TripStatus.SCHEDULED}, "check in to")

    trip.status = TripStatus.DRIVER_CHECKED_IN
    record_event(db, trip, EventType.DRIVER_CHECKED_IN, now)
    db.commit()
    db.refresh(trip)
    return trip


def arrive(
    db: Session, trip_id: int, latitude: float, longitude: float, now: datetime
) -> Trip:
    """One-time geofence check at the pickup point.

    The coordinates are stored only if they fall inside the geofence.
    """
    trip = get_trip(db, trip_id)
    _require_status(
        trip, {TripStatus.SCHEDULED, TripStatus.DRIVER_CHECKED_IN}, "mark arrival for"
    )

    schedule = _schedule_for(db, trip)
    route = db.get(Route, schedule.route_id)
    assert route is not None
    point = pickup_point(route, schedule.direction)

    distance = distance_meters(latitude, longitude, point.latitude, point.longitude)
    if distance > point.radius_meters:
        raise OutsideGeofenceError(
            f"Location is {distance:.0f} m from {point.name}; "
            f"must be within {point.radius_meters} m."
        )

    departure_at = scheduled_departure_at(schedule, trip.service_date)
    trip.status = TripStatus.ARRIVED
    trip.actual_arrival_at = now
    record_event(
        db,
        trip,
        EventType.ARRIVED,
        now,
        latitude=latitude,
        longitude=longitude,
        location_verified=True,
        metadata={
            "distance_meters": round(distance, 1),
            "minutes_before_departure": to_minutes(departure_at - now),
        },
    )
    db.commit()
    db.refresh(trip)
    return trip


def depart(db: Session, trip_id: int, now: datetime) -> Trip:
    """Departure is allowed only from the scheduled time minus the tolerance.

    A too-early attempt is recorded as an event (for HR review) and rejected.
    """
    trip = get_trip(db, trip_id)
    _require_status(trip, {TripStatus.ARRIVED}, "depart")

    schedule = _schedule_for(db, trip)
    departure_at = scheduled_departure_at(schedule, trip.service_date)
    earliest = departure_at - timedelta(
        minutes=schedule.early_departure_tolerance_minutes
    )

    if now < earliest:
        record_event(
            db,
            trip,
            EventType.EARLY_DEPARTURE_ATTEMPT,
            now,
            metadata={"minutes_before_departure": to_minutes(departure_at - now)},
        )
        db.commit()
        local = earliest.astimezone(SERVICE_TIMEZONE).strftime("%H:%M")
        raise DepartureTooEarlyError(f"Departure is not allowed before {local}.")

    trip.status = TripStatus.DEPARTED
    trip.actual_departure_at = now
    record_event(
        db,
        trip,
        EventType.DEPARTED,
        now,
        metadata={"minutes_after_schedule": to_minutes(now - departure_at)},
    )
    db.commit()
    db.refresh(trip)
    return trip


def complete(
    db: Session, trip_id: int, now: datetime, passenger_count: int | None = None
) -> Trip:
    trip = get_trip(db, trip_id)
    _require_status(trip, {TripStatus.DEPARTED}, "complete")

    if passenger_count is not None:
        cab = db.get(Cab, _schedule_for(db, trip).cab_id)
        assert cab is not None
        if passenger_count > cab.capacity:
            raise PassengerCountError(
                f"Passenger count {passenger_count} exceeds cab capacity "
                f"{cab.capacity}."
            )
        trip.passenger_count = passenger_count

    trip.status = TripStatus.COMPLETED
    trip.completed_at = now
    record_event(db, trip, EventType.COMPLETED, now)
    db.commit()
    db.refresh(trip)
    return trip


def cancel(db: Session, trip_id: int, now: datetime, reason: str | None) -> Trip:
    trip = get_trip(db, trip_id)
    _require_status(trip, CANCELLABLE, "cancel")

    trip.status = TripStatus.CANCELLED
    record_event(
        db,
        trip,
        EventType.CANCELLED,
        now,
        metadata={"reason": reason} if reason else None,
    )
    db.commit()
    db.refresh(trip)
    return trip


def list_events(db: Session, trip_id: int) -> list[TripEvent]:
    get_trip(db, trip_id)
    statement = (
        select(TripEvent)
        .where(TripEvent.trip_id == trip_id)
        .order_by(TripEvent.occurred_at, TripEvent.id)
    )
    return list(db.scalars(statement).all())
