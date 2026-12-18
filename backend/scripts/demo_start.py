"""Start the public demo: a fresh, fully populated app on every start.

Used as the demo image's entry point (Dockerfile.demo). On hosts with an
ephemeral disk (e.g. Render's free plan) every wake-up is a clean start, so
visitors always get a complete demo:

1. apply migrations
2. if the database is empty: seed demo data, simulate four weeks of history
   and create trips around the current time (one on the way, one at the
   pickup, one with the driver ready, more coming up), so the board is live
   whatever time someone opens it
3. start uvicorn on $PORT (replaces this process)

Seeding runs in-process through the real API with background checks off;
the server's own background checks start with uvicorn.
"""

import os
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND / "scripts"))

TIMEZONE = os.getenv("SERVICE_TIMEZONE", "Asia/Kolkata")
HISTORY_DAYS = int(os.getenv("DEMO_HISTORY_DAYS", "28"))

# (minutes from now, actions to play now) for the live trips.
LIVE_TRIPS = [
    (1, ["check-in", "arrive", "depart"]),  # on the way
    (4, ["check-in", "arrive"]),  # cab at pickup, leaves soon
    (15, ["check-in"]),  # driver ready
    (35, []),
    (70, []),
    (110, []),
]


class InProcessApi:
    """seed_demo.Api's interface over FastAPI's TestClient (no server yet)."""

    def __init__(self, client) -> None:
        self.client = client

    def call(self, method: str, path: str, body: object | None = None):
        response = self.client.request(method, f"/api{path}", json=body)
        if response.status_code >= 400 and response.status_code != 409:
            sys.exit(f"{method} {path} failed: {response.status_code} {response.text}")
        return response.json() if response.content else None

    def post(self, path: str, body: object = None):
        return self.call("POST", path, body if body is not None else {})


def pickup(route: dict, direction: str) -> tuple[float, float]:
    if direction == "office_to_metro":
        return route["destination_latitude"], route["destination_longitude"]
    return route["pickup_latitude"], route["pickup_longitude"]


def live_trips(api: InProcessApi) -> int:
    now = datetime.now(ZoneInfo(TIMEZONE))
    direction = "metro_to_office" if now.hour < 13 else "office_to_metro"
    routes = api.call("GET", "/routes")
    cabs = api.call("GET", "/cabs")
    drivers = api.call("GET", "/drivers")

    created = []
    for i, (offset, actions) in enumerate(LIVE_TRIPS):
        departs = (now + timedelta(minutes=offset)).replace(second=0, microsecond=0)
        if departs.date() != now.date():
            continue  # would run past midnight
        route = routes[i % len(routes)]
        schedule = api.post(
            "/schedules",
            {
                "route_id": route["id"],
                "cab_id": cabs[i % len(cabs)]["id"],
                "driver_id": drivers[i % len(drivers)]["id"],
                "direction": direction,
                "scheduled_departure": departs.strftime("%H:%M"),
            },
        )
        created.append((schedule["id"], route, actions))

    api.post("/trips/generate", {"service_date": now.date().isoformat()})
    trips = {
        t["schedule_id"]: t["id"]
        for t in api.call("GET", f"/trips?service_date={now.date().isoformat()}")
    }
    for schedule_id, route, actions in created:
        trip_id = trips[schedule_id]
        for action in actions:
            if action == "arrive":
                lat, lon = pickup(route, direction)
                api.post(
                    f"/trips/{trip_id}/arrive", {"latitude": lat, "longitude": lon}
                )
            else:
                api.post(f"/trips/{trip_id}/{action}")
    return len(created)


def populate() -> None:
    from fastapi.testclient import TestClient
    from seed_demo import seed
    from simulate_history import simulate

    from app.core import settings
    from app.main import app

    settings.RELIABILITY_CHECK_INTERVAL_SECONDS = 0  # the server runs them later
    with TestClient(app) as client:
        api = InProcessApi(client)
        if api.call("GET", "/routes"):
            print("Database already has data; starting as is.")
            return
        seed(api, TIMEZONE)
        simulate(HISTORY_DAYS, seed=7)
        print(f"Created {live_trips(api)} live trips around the current time.")


def main() -> None:
    os.chdir(BACKEND)
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)
    populate()
    port = os.getenv("PORT", "8000")
    sys.stdout.flush()  # execvp discards anything still buffered
    os.execvp(
        sys.executable,
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "0.0.0.0",
            "--port",
            port,
            "--proxy-headers",
            "--forwarded-allow-ips",
            "*",
        ],
    )


if __name__ == "__main__":
    main()
