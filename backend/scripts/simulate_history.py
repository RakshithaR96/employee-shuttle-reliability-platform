"""Simulate past days of trips so the analytics page has history to show.

Run after scripts/seed_demo.py, from backend/, against the same database as
the API (same DATABASE_URL, or the default SQLite file):

    python scripts/simulate_history.py              # the last 28 days
    python scripts/simulate_history.py --days 56 --seed 3

Trips are played through the real domain services (check-in, arrival,
departure, completion, cancellation, reliability rules, rider reports) with
past timestamps, so the history follows exactly the same rules as live
trips. Each driver has a reliability profile, and one route has a bad
"roadworks" week, so trends and comparisons have something to show.
Sundays have no service. Refuses to run if any past trips already exist.
Notifications created for past days are marked read, so inboxes stay usable.
"""

import argparse
import random
import sys
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import func, select, update  # noqa: E402

from app.core.settings import SERVICE_TIMEZONE  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models.cab import Cab  # noqa: E402
from app.models.enums import IncidentCategory, TripStatus  # noqa: E402
from app.models.notification import Notification  # noqa: E402
from app.models.route import Route  # noqa: E402
from app.models.schedule import Schedule  # noqa: E402
from app.models.subscription import RouteSubscription  # noqa: E402
from app.models.trip import Trip  # noqa: E402
from app.services import exceptions, incidents, trips  # noqa: E402
from app.services.geo import pickup_point  # noqa: E402


@dataclass(frozen=True)
class Profile:
    """How a driver tends to behave on a trip."""

    miss: float  # never shows up
    late: float  # arrives after departure time
    late_checkin: float  # checks in after the check-in due time (or not at all)
    early_attempt: float  # tries to leave before the window


# Drivers in seed order: reliable, average, struggling.
PROFILES = [
    Profile(miss=0.01, late=0.06, late_checkin=0.05, early_attempt=0.02),
    Profile(miss=0.03, late=0.15, late_checkin=0.15, early_attempt=0.06),
    Profile(miss=0.07, late=0.28, late_checkin=0.30, early_attempt=0.10),
]
CANCEL = 0.02
ROADWORKS_DAYS_AGO = range(8, 15)  # one bad week on the last route
ROADWORKS_EXTRA_LATE = 0.35


def minutes(n: float) -> timedelta:
    return timedelta(minutes=n)


def play_trip(db, rng: random.Random, trip: Trip, profile: Profile, roadworks: bool):
    schedule = db.get(Schedule, trip.schedule_id)
    route = db.get(Route, schedule.route_id)
    cab = db.get(Cab, schedule.cab_id)
    # Services store times as given; keep them UTC like the app's clock does.
    departure = trips.scheduled_departure_at(schedule, trip.service_date).astimezone(
        UTC
    )
    pickup = pickup_point(route, schedule.direction)

    if rng.random() < CANCEL:
        trips.cancel(db, trip.id, departure - minutes(90), "Cab under maintenance")
        return
    if rng.random() < profile.miss + (0.05 if roadworks else 0):
        return  # nobody comes; the reliability rules mark it missed

    late = rng.random() < profile.late + (ROADWORKS_EXTRA_LATE if roadworks else 0)
    arrival = departure + (
        minutes(rng.uniform(3, 18)) if late else -minutes(rng.uniform(1, 9))
    )

    if rng.random() < profile.late_checkin:
        if rng.random() < 0.5:  # checks in late
            checkin = departure - minutes(rng.uniform(0, 4))
            trips.check_in(db, trip.id, min(checkin, arrival - minutes(1)))
        # else: never checks in and taps Arrived directly
    else:
        trips.check_in(db, trip.id, arrival - minutes(rng.uniform(8, 25)))

    trips.arrive(db, trip.id, pickup.latitude, pickup.longitude, arrival)

    earliest = departure - minutes(schedule.early_departure_tolerance_minutes)
    if arrival < earliest - minutes(1) and rng.random() < profile.early_attempt:
        try:
            trips.depart(db, trip.id, arrival + minutes(0.5))
        except trips.DepartureTooEarlyError:
            pass  # recorded as an early departure attempt

    departed = max(earliest + minutes(rng.uniform(0, 2.5)), arrival + minutes(1))
    trips.depart(db, trip.id, departed)
    riders = rng.randint(max(1, cab.capacity // 3), cab.capacity)
    trips.complete(db, trip.id, departed + minutes(rng.uniform(30, 50)), riders)


def report_incidents(db, rng: random.Random, service_date: date) -> None:
    day_trips = db.scalars(select(Trip).where(Trip.service_date == service_date))
    for trip in day_trips:
        schedule = db.get(Schedule, trip.schedule_id)
        departure = trips.scheduled_departure_at(schedule, service_date).astimezone(UTC)
        if trip.status == TripStatus.MISSED:
            category, chance = IncidentCategory.CAB_DID_NOT_ARRIVE, 0.6
        elif trip.actual_arrival_at and (
            trips.as_utc(trip.actual_arrival_at) - departure > minutes(10)
        ):
            category, chance = IncidentCategory.CAB_LATE, 0.35
        else:
            continue
        riders = db.scalars(
            select(RouteSubscription.employee_id).where(
                RouteSubscription.route_id == schedule.route_id
            )
        ).all()
        if not riders or rng.random() > chance:
            continue
        reported_at = departure + minutes(rng.uniform(20, 120))
        view = incidents.report(
            db, trip.id, rng.choice(riders), category, None, reported_at
        )
        if rng.random() < 0.85:  # most get resolved within a couple of days
            incidents.resolve(
                db,
                view.incident.id,
                rng.choice(
                    [
                        "Spoke to the driver.",
                        "Vendor informed; backup cab arranged.",
                        "Route timing adjusted.",
                        None,
                    ]
                ),
                reported_at + timedelta(hours=rng.uniform(4, 48)),
            )


def simulate(days: int, seed: int) -> None:
    rng = random.Random(seed)
    today = datetime.now(SERVICE_TIMEZONE).date()

    with SessionLocal() as db:
        if db.scalar(select(func.count(Trip.id)).where(Trip.service_date < today)):
            sys.exit("Past trips already exist; simulate history only once.")
        schedules = db.scalars(select(Schedule).order_by(Schedule.id)).all()
        if not schedules:
            sys.exit("No schedules yet; run scripts/seed_demo.py first.")
        driver_ids = sorted({s.driver_id for s in schedules})
        profile_of = {
            d: PROFILES[min(i, len(PROFILES) - 1)] for i, d in enumerate(driver_ids)
        }
        last_route = max(s.route_id for s in schedules)

        simulated = 0
        for days_ago in range(days, 0, -1):
            service_date = today - timedelta(days=days_ago)
            if service_date.weekday() == 6:  # no service on Sundays
                continue
            roadworks_today = days_ago in ROADWORKS_DAYS_AGO
            for trip in trips.generate_trips(db, service_date):
                schedule = db.get(Schedule, trip.schedule_id)
                play_trip(
                    db,
                    rng,
                    trip,
                    profile_of[schedule.driver_id],
                    roadworks_today and schedule.route_id == last_route,
                )
                simulated += 1
            end_of_day = datetime.combine(
                service_date, datetime.max.time(), tzinfo=SERVICE_TIMEZONE
            ).astimezone(UTC)
            exceptions.evaluate(db, service_date, end_of_day)
            report_incidents(db, rng, service_date)

        past = select(Trip.id).where(Trip.service_date < today)
        db.execute(
            update(Notification)
            .where(Notification.trip_id.in_(past), Notification.read_at.is_(None))
            .values(read_at=Notification.created_at)
        )
        db.commit()

    print(f"Simulated {simulated} trips over the {days} days before {today}.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--days", type=int, default=28, help="days of history (max 180)"
    )
    parser.add_argument("--seed", type=int, default=7, help="random seed (repeatable)")
    args = parser.parse_args()
    if not 1 <= args.days <= 180:
        parser.error("--days must be between 1 and 180")
    simulate(args.days, args.seed)


if __name__ == "__main__":
    main()
