"""Fill an empty database with demo data through the public API.

Creates routes, cabs, drivers, schedules, employees and route subscriptions,
then generates today's trips. Uses only the standard library.

    uvicorn app.main:app            # in one terminal
    python scripts/seed_demo.py     # in another (from backend/)

Pass --base-url to target another server. Refuses to run if routes already
exist, so it never duplicates data.
"""

import argparse
import json
import sys
from datetime import datetime
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

METRO = ("Pattanagere Metro Station", 12.9101, 77.5018)
KENGERI = ("Kengeri Metro Station", 12.9077, 77.4827)
OFFICE = ("Office Campus", 12.9352, 77.6245)

# A route is a metro-office pair: metro_to_office trips pick up at the metro
# station, office_to_metro trips pick up at the office.
ROUTES = [
    ("Pattanagere Metro – Office", METRO, OFFICE),
    ("Kengeri Metro – Office", KENGERI, OFFICE),
]

CABS = [
    ("KA01AB1234", "Shuttle 1", 6),
    ("KA01AB5678", "Shuttle 2", 6),
    ("KA05CD4321", "Shuttle 3", 12),
]

DRIVERS = [
    ("Ravi Kumar", "+91 98450 11111"),
    ("Suresh Gowda", "+91 98450 22222"),
    ("Manjunath S", "+91 98450 33333"),
]

# (route index, cab index, driver index, direction, departure)
SCHEDULES = [
    (0, 0, 0, "metro_to_office", "08:30"),
    (0, 1, 1, "metro_to_office", "09:15"),
    (1, 2, 2, "metro_to_office", "08:45"),
    (0, 0, 0, "office_to_metro", "17:45"),
    (1, 2, 2, "office_to_metro", "18:30"),
]

# (code, name, subscribed route indexes)
EMPLOYEES = [
    ("E1001", "Asha Rao", [0]),
    ("E1002", "Kiran Patil", [0]),
    ("E1003", "Meera Iyer", [1]),
    ("E1004", "Arjun Shetty", [0]),
    ("E1005", "Divya Nair", [0, 1]),
    ("E1006", "Rahul Menon", [1]),
]


class Api:
    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")

    def call(self, method: str, path: str, body: object | None = None) -> Any:
        data = json.dumps(body).encode() if body is not None else None
        request = Request(
            f"{self.base_url}/api{path}",
            data=data,
            method=method,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urlopen(request) as response:
                payload = response.read()
        except HTTPError as exc:
            sys.exit(f"{method} {path} failed: {exc.code} {exc.read().decode()}")
        return json.loads(payload) if payload else None

    def post(self, path: str, body: object) -> Any:
        return self.call("POST", path, body)


def seed(api: Api, timezone: str) -> None:
    if api.call("GET", "/routes"):
        sys.exit("Routes already exist; seed only an empty database.")

    route_ids = []
    for name, (pickup, plat, plon), (dest, dlat, dlon) in ROUTES:
        route = api.post(
            "/routes",
            {
                "name": name,
                "pickup_name": pickup,
                "pickup_latitude": plat,
                "pickup_longitude": plon,
                "destination_name": dest,
                "destination_latitude": dlat,
                "destination_longitude": dlon,
            },
        )
        route_ids.append(route["id"])

    cab_ids = [
        api.post(
            "/cabs",
            {"registration_number": reg, "display_name": name, "capacity": seats},
        )["id"]
        for reg, name, seats in CABS
    ]
    driver_ids = [
        api.post("/drivers", {"name": name, "phone": phone})["id"]
        for name, phone in DRIVERS
    ]

    for route, cab, driver, direction, departure in SCHEDULES:
        api.post(
            "/schedules",
            {
                "route_id": route_ids[route],
                "cab_id": cab_ids[cab],
                "driver_id": driver_ids[driver],
                "direction": direction,
                "scheduled_departure": departure,
            },
        )

    for code, name, routes in EMPLOYEES:
        email = f"{name.split()[0].lower()}@example.com"
        employee = api.post(
            "/employees", {"employee_code": code, "name": name, "email": email}
        )
        for route in routes:
            api.post(
                f"/routes/{route_ids[route]}/subscribers",
                {"employee_id": employee["id"]},
            )

    today = datetime.now(ZoneInfo(timezone)).date().isoformat()
    trips = api.post("/trips/generate", {"service_date": today})

    print(
        f"Seeded {len(ROUTES)} routes, {len(CABS)} cabs, {len(DRIVERS)} drivers, "
        f"{len(SCHEDULES)} schedules, {len(EMPLOYEES)} employees and "
        f"{len(trips)} trips for {today}."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument(
        "--timezone",
        default="Asia/Kolkata",
        help="service timezone, used to pick today's date for trips",
    )
    args = parser.parse_args()
    seed(Api(args.base_url), args.timezone)


if __name__ == "__main__":
    main()
