"""Turn trip events into in-app notifications for employees and HR.

`notify` runs inside `record_event`, in the same transaction as the event,
so every notification is tied to exactly one event and is never sent twice.

    Event                    Employees (route subscribers)   HR inbox
    driver_checked_in        trip_confirmed                  -
    arrived                  cab_arrived                     -
    delay_detected           delay                           -
    cancelled                trip_cancelled                  -
    missed_pickup            pickup_missed                   missed_pickup
    missing_check_in         -                               driver_not_checked_in
    early_departure_attempt  -                               early_departure_attempt
    late_arrival             -                               significant_delay *
    trip_not_completed       -                               trip_not_completed
    issue_reported           -                               incident_reported
    incident_resolved        incident_resolved, only to the employee who reported it

    * only when the cab was at least SIGNIFICANT_DELAY_MINUTES late
"""

from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import settings
from app.models.employee import Employee
from app.models.enums import Audience, EventType, IncidentCategory, NotificationKind
from app.models.notification import Notification
from app.models.route import Route
from app.models.schedule import Schedule
from app.models.subscription import RouteSubscription
from app.models.trip import Trip, TripEvent
from app.services.geo import pickup_point

Details = dict[str, object]

CATEGORY_LABEL: dict[str, str] = {
    IncidentCategory.CAB_DID_NOT_ARRIVE: "Cab did not arrive",
    IncidentCategory.CAB_LEFT_EARLY: "Cab left early",
    IncidentCategory.CAB_LATE: "Cab was late",
    IncidentCategory.WRONG_CAB: "Wrong cab",
    IncidentCategory.DRIVER_CONDUCT: "Driver conduct",
    IncidentCategory.OTHER: "Other",
}

MESSAGE_LIMIT = 255  # Notification.message column size


class TripContext:
    """What a message needs to name the trip: its time, route and pickup."""

    def __init__(self, db: Session, trip: Trip) -> None:
        schedule = db.get(Schedule, trip.schedule_id)
        assert schedule is not None
        route = db.get(Route, schedule.route_id)
        assert route is not None
        self.route_id = route.id
        self.route = route.name
        # The pickup side depends on direction (the office for office_to_metro).
        self.pickup = pickup_point(route, schedule.direction).name
        self.time = schedule.scheduled_departure.strftime("%H:%M")
        self.date = trip.service_date.isoformat()


Message = Callable[[TripContext, Details], str | None]


def _minutes(details: Details, key: str) -> str:
    return f"{details.get(key, 0):g}"


EMPLOYEE_MESSAGES: dict[str, tuple[NotificationKind, Message]] = {
    EventType.DRIVER_CHECKED_IN: (
        NotificationKind.TRIP_CONFIRMED,
        lambda c, d: (
            f"Your {c.time} shuttle from {c.pickup} is confirmed: "
            "the driver has checked in."
        ),
    ),
    EventType.ARRIVED: (
        NotificationKind.CAB_ARRIVED,
        lambda c, d: f"Your shuttle has arrived at {c.pickup} and leaves at {c.time}.",
    ),
    EventType.DELAY_DETECTED: (
        NotificationKind.DELAY,
        lambda c, d: (
            f"Your {c.time} shuttle from {c.pickup} is running late "
            "and has not arrived yet."
        ),
    ),
    EventType.CANCELLED: (
        NotificationKind.TRIP_CANCELLED,
        lambda c, d: (
            f"Your {c.time} shuttle from {c.pickup} on {c.date} "
            "is cancelled" + (f": {d['reason']}." if d.get("reason") else ".")
        ),
    ),
    EventType.MISSED_PICKUP: (
        NotificationKind.PICKUP_MISSED,
        lambda c, d: (
            f"Your {c.time} shuttle did not reach {c.pickup}. HR has been alerted."
        ),
    ),
}


def _clip(text: str) -> str:
    return text if len(text) <= MESSAGE_LIMIT else text[: MESSAGE_LIMIT - 1] + "…"


def _category(d: Details) -> str:
    return CATEGORY_LABEL.get(str(d.get("category")), "Other")


def _incident_reported(c: TripContext, d: Details) -> str:
    text = f"Rider report on the {c.time} {c.route} trip ({c.date}): {_category(d)}"
    description = d.get("description")
    return _clip(f'{text} – "{description}"' if description else f"{text}.")


def _incident_resolved(c: TripContext, d: Details) -> str:
    text = (
        f"Your report about the {c.time} shuttle on {c.date} "
        f"({_category(d).lower()}) has been resolved"
    )
    note = d.get("note")
    return _clip(f"{text}: {note}" if note else f"{text}.")


# Employee notifications that go only to one employee named in the event.
REPORTER_ONLY: dict[str, tuple[NotificationKind, Message]] = {
    EventType.INCIDENT_RESOLVED: (
        NotificationKind.INCIDENT_RESOLVED,
        _incident_resolved,
    ),
}


def _significant_delay(c: TripContext, d: Details) -> str | None:
    minutes_late = float(d.get("minutes_late", 0))  # type: ignore[arg-type]
    if minutes_late < settings.SIGNIFICANT_DELAY_MINUTES:
        return None
    return (
        f"Significant delay: the {c.time} {c.route} cab reached {c.pickup} "
        f"{minutes_late:g} min late ({c.date})."
    )


HR_MESSAGES: dict[str, tuple[NotificationKind, Message]] = {
    EventType.MISSING_CHECK_IN: (
        NotificationKind.DRIVER_NOT_CHECKED_IN,
        lambda c, d: (
            f"Driver has not checked in for the {c.time} {c.route} trip "
            f"({c.date}); departure in {_minutes(d, 'minutes_to_departure')} min."
        ),
    ),
    EventType.EARLY_DEPARTURE_ATTEMPT: (
        NotificationKind.EARLY_DEPARTURE_ATTEMPT,
        lambda c, d: (
            f"Early departure blocked on the {c.time} {c.route} trip "
            f"({c.date}): {_minutes(d, 'minutes_before_departure')} min early."
        ),
    ),
    EventType.MISSED_PICKUP: (
        NotificationKind.MISSED_PICKUP,
        lambda c, d: (
            f"Missed pickup: the {c.time} {c.route} trip did not reach "
            f"{c.pickup} ({c.date})."
        ),
    ),
    EventType.LATE_ARRIVAL: (NotificationKind.SIGNIFICANT_DELAY, _significant_delay),
    EventType.ISSUE_REPORTED: (NotificationKind.INCIDENT_REPORTED, _incident_reported),
    EventType.TRIP_NOT_COMPLETED: (
        NotificationKind.TRIP_NOT_COMPLETED,
        lambda c, d: (
            f"The {c.time} {c.route} trip ({c.date}) has not been "
            f"completed {_minutes(d, 'minutes_since_departure')} min after departure."
        ),
    ),
}


def _subscribers(db: Session, route_id: int) -> list[int]:
    statement = (
        select(Employee.id)
        .join(RouteSubscription, RouteSubscription.employee_id == Employee.id)
        .where(RouteSubscription.route_id == route_id, Employee.is_active.is_(True))
        .order_by(Employee.id)
    )
    return list(db.scalars(statement))


def notify(
    db: Session, trip: Trip, event: TripEvent, details: Details | None
) -> list[Notification]:
    """Create the notifications for one just-recorded event (not committed)."""
    employee_rule = EMPLOYEE_MESSAGES.get(event.event_type)
    reporter_rule = REPORTER_ONLY.get(event.event_type)
    hr_rule = HR_MESSAGES.get(event.event_type)
    if employee_rule is None and reporter_rule is None and hr_rule is None:
        return []

    context = TripContext(db, trip)
    details = details or {}
    created: list[Notification] = []

    def add(audience: Audience, kind: str, message: str, employee_id: int | None):
        notification = Notification(
            trip_id=trip.id,
            trip_event_id=event.id,
            audience=audience,
            employee_id=employee_id,
            kind=kind,
            message=message,
            created_at=event.occurred_at,
        )
        db.add(notification)
        created.append(notification)

    if employee_rule is not None:
        kind, build = employee_rule
        message = build(context, details)
        if message is not None:
            for employee_id in _subscribers(db, context.route_id):
                add(Audience.EMPLOYEE, kind, message, employee_id)

    if reporter_rule is not None and isinstance(details.get("employee_id"), int):
        kind, build = reporter_rule
        message = build(context, details)
        if message is not None:
            add(Audience.EMPLOYEE, kind, message, int(details["employee_id"]))

    if hr_rule is not None:
        kind, build = hr_rule
        message = build(context, details)
        if message is not None:
            add(Audience.HR, kind, message, None)

    return created


def list_notifications(
    db: Session,
    audience: Audience,
    employee_id: int | None = None,
    unread_only: bool = False,
) -> list[Notification]:
    """An inbox, newest first: HR's shared inbox or one employee's."""
    statement = select(Notification).where(Notification.audience == audience)
    if audience == Audience.EMPLOYEE:
        statement = statement.where(Notification.employee_id == employee_id)
    if unread_only:
        statement = statement.where(Notification.read_at.is_(None))
    statement = statement.order_by(
        Notification.created_at.desc(), Notification.id.desc()
    )
    return list(db.scalars(statement))


def mark_read(db: Session, notification: Notification, now: datetime) -> None:
    if notification.read_at is None:
        notification.read_at = now.astimezone(UTC)
        db.commit()
