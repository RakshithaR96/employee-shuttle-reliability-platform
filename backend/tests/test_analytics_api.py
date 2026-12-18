"""Reliability analytics over a date range.

Every trip departs at 08:30 IST (03:00 UTC): check-in due 08:25 (02:55 UTC),
on time up to 08:32 (03:02 UTC), earliest departure 08:28 (02:58 UTC).

On 1 Dec:
  T1  route A, driver X  checked in 02:40, early departure attempt 02:52,
                         arrived 02:50, departed 03:00, completed -> all on time
  T2  route A, driver Y  checked in 02:57 (late), arrived 03:06 (6 min late),
                         departed 03:07 (late), completed; rider report resolved
  T3  route B, driver X  never shows up -> missed; rider report open
  T4  route B, driver Y  cancelled
On 2 Dec:
  T5  route A, driver X  scheduled, nothing happened yet
"""

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient

from app.core.clock import utc_now
from app.main import app
from tests.test_exceptions_api import at
from tests.test_trips_api import OFFICE, PICKUP, Clock

ROUTE = {
    "pickup_name": "Pattanagere Metro",
    "pickup_latitude": PICKUP[0],
    "pickup_longitude": PICKUP[1],
    "destination_name": "Office",
    "destination_latitude": OFFICE[0],
    "destination_longitude": OFFICE[1],
}


@pytest.fixture()
def clock(client: TestClient) -> Generator[Clock]:
    fake = Clock()
    app.dependency_overrides[utc_now] = fake
    yield fake
    app.dependency_overrides.pop(utc_now, None)


@pytest.fixture()
def scenario(client: TestClient, clock: Clock) -> dict[str, int]:
    post = client.post
    route_a = post("/api/routes", json={**ROUTE, "name": "Route A"}).json()["id"]
    route_b = post("/api/routes", json={**ROUTE, "name": "Route B"}).json()["id"]
    driver_x = post("/api/drivers", json={"name": "Xavier", "phone": "9845000001"})
    driver_y = post("/api/drivers", json={"name": "Yash", "phone": "9845000002"})
    x, y = driver_x.json()["id"], driver_y.json()["id"]

    def trip(route: int, driver: int, service_date: str = "2026-12-01") -> int:
        cab = post(
            "/api/cabs",
            json={
                "registration_number": f"KA01AN{route}{driver}{service_date[-1]}",
                "display_name": "Cab",
                "capacity": 6,
            },
        ).json()["id"]
        schedule = post(
            "/api/schedules",
            json={
                "route_id": route,
                "cab_id": cab,
                "driver_id": driver,
                "direction": "metro_to_office",
                "scheduled_departure": "08:30",
            },
        ).json()["id"]
        return post(
            "/api/trips", json={"schedule_id": schedule, "service_date": service_date}
        ).json()["id"]

    def arrive(trip_id: int) -> None:
        post(
            f"/api/trips/{trip_id}/arrive",
            json={"latitude": PICKUP[0], "longitude": PICKUP[1]},
        )

    t1, t2, t3, t4 = (
        trip(route_a, x),
        trip(route_a, y),
        trip(route_b, x),
        trip(route_b, y),
    )
    t5 = trip(route_a, x, "2026-12-02")

    rider = post(
        "/api/employees",
        json={"employee_code": "E1", "name": "Asha", "email": "asha@example.com"},
    ).json()["id"]
    for route in (route_a, route_b):
        post(f"/api/routes/{route}/subscribers", json={"employee_id": rider})

    clock.now = at(2, 40)
    post(f"/api/trips/{t1}/check-in")
    clock.now = at(2, 50)
    arrive(t1)
    clock.now = at(2, 52)
    assert post(f"/api/trips/{t1}/depart").status_code == 409  # early attempt
    clock.now = at(3, 0)
    post(f"/api/trips/{t1}/depart")
    post(f"/api/trips/{t1}/complete", json={"passenger_count": 4})

    clock.now = at(2, 57)
    post(f"/api/trips/{t2}/check-in")
    clock.now = at(3, 6)
    arrive(t2)
    clock.now = at(3, 7)
    post(f"/api/trips/{t2}/depart")
    post(f"/api/trips/{t2}/complete", json={})

    post(f"/api/trips/{t4}/cancel", json={"reason": "Holiday"})
    clock.now = at(3, 15)
    post("/api/exceptions/evaluate", json={"service_date": "2026-12-01"})  # T3 missed

    late = post(
        f"/api/trips/{t2}/incidents",
        json={"employee_id": rider, "category": "cab_late"},
    ).json()["id"]
    post(
        f"/api/trips/{t3}/incidents",
        json={"employee_id": rider, "category": "cab_did_not_arrive"},
    )
    post(f"/api/incidents/{late}/resolve", json={})

    return {"route_a": route_a, "route_b": route_b, "x": x, "y": y, "t5": t5}


def analytics(client: TestClient, start: str, end: str) -> dict:
    response = client.get("/api/analytics", params={"start": start, "end": end})
    assert response.status_code == 200, response.text
    return response.json()


def test_summary(client: TestClient, scenario: dict[str, int]) -> None:
    summary = analytics(client, "2026-12-01", "2026-12-02")["summary"]

    assert summary == {
        "trips": 5,
        "operated": 4,
        "cancelled": 1,
        "completed": 2,
        "missed": 1,
        "missed_pct": 25.0,
        "on_time_departure_pct": 50.0,
        "on_time_arrival_pct": 50.0,
        "avg_delay_minutes": 3.0,
        "checkin_compliance_pct": 25.0,
        "early_departure_attempts": 1,
        "incidents": 2,
        "open_incidents": 1,
    }


def test_daily_covers_every_date_in_the_range(
    client: TestClient, scenario: dict[str, int]
) -> None:
    daily = analytics(client, "2026-11-30", "2026-12-02")["daily"]

    assert [d["date"] for d in daily] == ["2026-11-30", "2026-12-01", "2026-12-02"]
    empty, first, second = daily
    assert empty["trips"] == 0
    assert empty["missed_pct"] is None
    assert empty["on_time_arrival_pct"] is None
    assert (first["trips"], first["operated"], first["missed_pct"]) == (4, 3, 33.3)
    assert first["checkin_compliance_pct"] == 33.3
    assert (second["trips"], second["missed_pct"]) == (1, 0.0)
    assert second["on_time_arrival_pct"] is None  # nothing arrived yet
    assert second["checkin_compliance_pct"] == 0.0


def test_by_route(client: TestClient, scenario: dict[str, int]) -> None:
    routes = {
        r["name"]: r for r in analytics(client, "2026-12-01", "2026-12-02")["by_route"]
    }

    assert list(routes) == ["Route A", "Route B"]
    a, b = routes["Route A"], routes["Route B"]
    assert a["id"] == scenario["route_a"]
    assert (a["trips"], a["completed"], a["missed"]) == (3, 2, 0)
    assert (a["on_time_arrival_pct"], a["avg_delay_minutes"]) == (50.0, 3.0)
    assert (a["incidents"], a["open_incidents"]) == (1, 0)
    assert (b["trips"], b["cancelled"], b["missed"], b["missed_pct"]) == (
        2,
        1,
        1,
        100.0,
    )
    assert (b["incidents"], b["open_incidents"]) == (1, 1)


def test_by_driver(client: TestClient, scenario: dict[str, int]) -> None:
    drivers = {
        d["name"]: d for d in analytics(client, "2026-12-01", "2026-12-02")["by_driver"]
    }

    x, y = drivers["Xavier"], drivers["Yash"]
    assert (x["trips"], x["missed"], x["checkin_compliance_pct"]) == (3, 1, 33.3)
    assert x["early_departure_attempts"] == 1
    assert (y["trips"], y["cancelled"], y["operated"]) == (2, 1, 1)
    assert (y["checkin_compliance_pct"], y["on_time_departure_pct"]) == (0.0, 0.0)


def test_range_limits_what_is_counted(
    client: TestClient, scenario: dict[str, int]
) -> None:
    only_second = analytics(client, "2026-12-02", "2026-12-02")

    assert only_second["summary"]["trips"] == 1
    assert [r["name"] for r in only_second["by_route"]] == ["Route A"]


def test_empty_range(client: TestClient) -> None:
    result = analytics(client, "2026-12-01", "2026-12-07")

    assert result["summary"]["trips"] == 0
    assert result["summary"]["on_time_arrival_pct"] is None
    assert len(result["daily"]) == 7
    assert result["by_route"] == [] and result["by_driver"] == []


def test_invalid_ranges(client: TestClient) -> None:
    def status(**params: str) -> int:
        return client.get("/api/analytics", params=params).status_code

    assert status(start="2026-12-02", end="2026-12-01") == 422
    assert status(start="2025-01-01", end="2026-12-01") == 422  # > 366 days
    assert status(start="2026-12-01") == 422
    assert status(start="2026-01-01", end="2026-12-31") == 200  # 365 days
