from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient

from app.core.clock import utc_now
from app.main import app
from tests.test_exceptions_api import arrive, at
from tests.test_trips_api import SERVICE_DATE, Clock, _create_schedule


@pytest.fixture()
def clock(client: TestClient) -> Generator[Clock]:
    fake = Clock()
    app.dependency_overrides[utc_now] = fake
    yield fake
    app.dependency_overrides.pop(utc_now, None)


def _trip(client: TestClient, service_date: str = SERVICE_DATE) -> int:
    schedule_id = _create_schedule(client)
    return client.post(
        "/api/trips", json={"schedule_id": schedule_id, "service_date": service_date}
    ).json()["id"]


def test_activity_log_lists_all_trips_newest_first(
    client: TestClient, clock: Clock
) -> None:
    first, second = _trip(client), _trip(client)
    client.post(f"/api/trips/{first}/check-in")
    clock.now = at(2, 45)
    client.post(f"/api/trips/{second}/check-in")
    clock.now = at(2, 50)
    arrive(client, first)

    events = client.get("/api/events", params={"service_date": SERVICE_DATE}).json()

    assert [(e["trip_id"], e["event_type"]) for e in events] == [
        (first, "arrived"),
        (second, "driver_checked_in"),
        (first, "driver_checked_in"),
    ]
    assert events[0]["details"]["distance_meters"] == 0.0


def test_activity_log_is_per_service_date(client: TestClient, clock: Clock) -> None:
    today, tomorrow = _trip(client), _trip(client, "2026-12-02")
    client.post(f"/api/trips/{today}/check-in")
    client.post(f"/api/trips/{tomorrow}/cancel", json={})

    events = client.get("/api/events", params={"service_date": SERVICE_DATE}).json()

    assert [e["trip_id"] for e in events] == [today]


def test_activity_log_limit(client: TestClient, clock: Clock) -> None:
    trip_id = _trip(client)
    client.post(f"/api/trips/{trip_id}/check-in")
    arrive(client, trip_id)

    events = client.get(
        "/api/events", params={"service_date": SERVICE_DATE, "limit": 1}
    ).json()

    assert [e["event_type"] for e in events] == ["arrived"]
    assert client.get("/api/events", params={"limit": 1}).status_code == 422
