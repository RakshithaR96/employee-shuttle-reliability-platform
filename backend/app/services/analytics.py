"""Reliability metrics over a date range (requirements §9 success metrics).

Definitions, with D = the trip's scheduled departure:

- operated trips: trips in the range that were not cancelled; every rate
  below is over operated trips (cancelled trips are counted separately)
- on-time departure: departed no later than D + LATE_ARRIVAL_GRACE_MINUTES
  (departing before the early tolerance is blocked by the lifecycle)
- on-time arrival: arrived at the pickup no later than D + grace
- average delay: mean of max(0, arrival - D) over trips that arrived
- missed: trips the reliability rules marked missed
- check-in compliance: the driver checked in no later than the schedule's
  check-in due time (D - late_checkin_threshold_minutes)
- early departure attempts: blocked departures recorded by the lifecycle
- incidents: rider reports on those trips (and how many are still open)
"""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import settings
from app.models.driver import Driver
from app.models.enums import EventType, IncidentStatus, TripStatus
from app.models.incident import Incident
from app.models.route import Route
from app.models.schedule import Schedule
from app.models.trip import Trip, TripEvent
from app.services.trips import as_utc, scheduled_departure_at

MAX_RANGE_DAYS = 366


class AnalyticsRangeError(ValueError):
    pass


def _pct(part: int, whole: int) -> float | None:
    return round(100 * part / whole, 1) if whole else None


@dataclass
class Tally:
    trips: int = 0
    cancelled: int = 0
    completed: int = 0
    missed: int = 0
    departed: int = 0
    on_time_departures: int = 0
    arrived: int = 0
    on_time_arrivals: int = 0
    delay_minutes: float = 0.0
    checked_in_on_time: int = 0
    early_departure_attempts: int = 0
    incidents: int = 0
    open_incidents: int = 0

    @property
    def operated(self) -> int:
        return self.trips - self.cancelled

    def metrics(self) -> dict[str, float | int | None]:
        return {
            "trips": self.trips,
            "operated": self.operated,
            "cancelled": self.cancelled,
            "completed": self.completed,
            "missed": self.missed,
            "missed_pct": _pct(self.missed, self.operated),
            "on_time_departure_pct": _pct(self.on_time_departures, self.departed),
            "on_time_arrival_pct": _pct(self.on_time_arrivals, self.arrived),
            "avg_delay_minutes": (
                round(self.delay_minutes / self.arrived, 1) if self.arrived else None
            ),
            "checkin_compliance_pct": _pct(self.checked_in_on_time, self.operated),
            "early_departure_attempts": self.early_departure_attempts,
            "incidents": self.incidents,
            "open_incidents": self.open_incidents,
        }


@dataclass
class Report:
    start: date
    end: date
    summary: Tally = field(default_factory=Tally)
    daily: dict[date, Tally] = field(default_factory=dict)
    by_route: dict[int, Tally] = field(default_factory=lambda: defaultdict(Tally))
    by_driver: dict[int, Tally] = field(default_factory=lambda: defaultdict(Tally))
    route_names: dict[int, str] = field(default_factory=dict)
    driver_names: dict[int, str] = field(default_factory=dict)


def build_report(db: Session, start: date, end: date) -> Report:
    if start > end:
        raise AnalyticsRangeError("start must be on or before end.")
    if (end - start).days + 1 > MAX_RANGE_DAYS:
        raise AnalyticsRangeError(f"The range can be at most {MAX_RANGE_DAYS} days.")

    report = Report(start, end)
    day = start
    while day <= end:
        report.daily[day] = Tally()
        day += timedelta(days=1)

    in_range = (Trip.service_date >= start, Trip.service_date <= end)
    rows = db.execute(
        select(Trip, Schedule)
        .join(Schedule, Trip.schedule_id == Schedule.id)
        .where(*in_range)
    ).all()
    if not rows:
        return report

    report.route_names = {r.id: r.name for r in db.scalars(select(Route))}
    report.driver_names = {d.id: d.name for d in db.scalars(select(Driver))}

    first_check_in: dict[int, datetime] = {}
    early_attempts: dict[int, int] = defaultdict(int)
    events = db.execute(
        select(TripEvent.trip_id, TripEvent.event_type, TripEvent.occurred_at)
        .join(Trip, TripEvent.trip_id == Trip.id)
        .where(
            *in_range,
            TripEvent.event_type.in_(
                [EventType.DRIVER_CHECKED_IN, EventType.EARLY_DEPARTURE_ATTEMPT]
            ),
        )
    ).all()
    for trip_id, event_type, occurred_at in events:
        if event_type == EventType.EARLY_DEPARTURE_ATTEMPT:
            early_attempts[trip_id] += 1
        else:
            at = as_utc(occurred_at)
            if trip_id not in first_check_in or at < first_check_in[trip_id]:
                first_check_in[trip_id] = at

    incidents: dict[int, list[str]] = defaultdict(list)
    for trip_id, incident_status in db.execute(
        select(Incident.trip_id, Incident.status)
        .join(Trip, Incident.trip_id == Trip.id)
        .where(*in_range)
    ).all():
        incidents[trip_id].append(incident_status)

    grace = timedelta(minutes=settings.LATE_ARRIVAL_GRACE_MINUTES)
    for trip, schedule in rows:
        tallies = (
            report.summary,
            report.daily[trip.service_date],
            report.by_route[schedule.route_id],
            report.by_driver[schedule.driver_id],
        )
        reports = incidents.get(trip.id, [])
        for t in tallies:
            t.trips += 1
            t.incidents += len(reports)
            t.open_incidents += reports.count(IncidentStatus.OPEN)
        if trip.status == TripStatus.CANCELLED:
            for t in tallies:
                t.cancelled += 1
            continue

        departure_at = scheduled_departure_at(schedule, trip.service_date)
        checkin_due = departure_at - timedelta(
            minutes=schedule.late_checkin_threshold_minutes
        )
        checked_in = first_check_in.get(trip.id)
        departed = trip.actual_departure_at and as_utc(trip.actual_departure_at)
        arrived = trip.actual_arrival_at and as_utc(trip.actual_arrival_at)

        for t in tallies:
            t.completed += trip.status == TripStatus.COMPLETED
            t.missed += trip.status == TripStatus.MISSED
            t.early_departure_attempts += early_attempts.get(trip.id, 0)
            t.checked_in_on_time += bool(checked_in and checked_in <= checkin_due)
            if departed:
                t.departed += 1
                t.on_time_departures += departed <= departure_at + grace
            if arrived:
                t.arrived += 1
                t.on_time_arrivals += arrived <= departure_at + grace
                late = (arrived - departure_at).total_seconds() / 60
                t.delay_minutes += max(0.0, late)

    return report
