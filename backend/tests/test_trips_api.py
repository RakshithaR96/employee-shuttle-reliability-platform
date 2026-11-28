from collections.abc import Generator
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.core.clock import utc_now
from app.main import app

PICKUP = (12.9101, 77.5018)  # metro station
OFFICE = (12.9352, 77.6245)
SERVICE_DATE = "2026-12-01"

# 08:30 IST departure == 03:00 UTC. Early tolerance 2 min -> earliest 02:58 UTC.
BEFORE_WINDOW = datetime(2026, 12, 1, 2, 50, tzinfo=UTC)  # 08:20 IST
IN_WINDOW = datetime(2026, 12, 1, 2, 59, tzinfo=UTC)  # 08:29 IST


class Clock:
    def __init__(self) -> None:
        self.now = datetime(2026, 12, 1, 2, 40, tzinfo=UTC)  # 08:10 IST

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture()
def clock(client: TestClient) -> Generator[Clock]:
    fake = Clock()
    app.dependency_overrides[utc_now] = fake
    yield fake
    app.dependency_overrides.pop(utc_now, None)


def _create_schedule(
    client: TestClient, direction: str = "metro_to_office", capacity: int = 6
) -> int:
    route = client.post(
        "/api/routes",
        json={
            "name": "Metro to Office",
            "pickup_name": "Pattanagere Metro",
            "pickup_latitude": PICKUP[0],
            "pickup_longitude": PICKUP[1],
            "destination_name": "Office",
            "destination_latitude": OFFICE[0],
            "destination_longitude": OFFICE[1],
            "geofence_radius_meters": 150,
        },
    ).json()
    count = len(client.get("/api/cabs").json())
    cab = client.post(
        "/api/cabs",
        json={
            "registration_number": f"KA01TR{count:04d}",
            "display_name": "Shuttle",
            "capacity": capacity,
        },
    ).json()
    driver = client.post(
        "/api/drivers", json={"name": "Driver", "phone": f"98450{count:05d}"}
    ).json()
    schedule = client.post(
        "/api/schedules",
        json={
            "route_id": route["id"],
            "cab_id": cab["id"],
            "driver_id": driver["id"],
            "direction": direction,
            "scheduled_departure": "08:30:00",
        },
    ).json()
    return schedule["id"]


@pytest.fixture()
def trip_id(client: TestClient) -> int:
    schedule_id = _create_schedule(client)
    response = client.post(
        "/api/trips", json={"schedule_id": schedule_id, "service_date": SERVICE_DATE}
    )
    assert response.status_code == 201
    return response.json()["id"]


def _arrive(client: TestClient, trip_id: int, point=PICKUP):
    return client.post(
        f"/api/trips/{trip_id}/arrive",
        json={"latitude": point[0], "longitude": point[1]},
    )


# ------------------------------------------------------------ creation


def test_create_trip(client: TestClient, trip_id: int) -> None:
    trip = client.get(f"/api/trips/{trip_id}").json()

    assert trip["status"] == "scheduled"
    assert trip["service_date"] == SERVICE_DATE
    assert trip["passenger_count"] == 0


def test_duplicate_trip_same_day_is_rejected(client: TestClient, trip_id: int) -> None:
    schedule_id = client.get(f"/api/trips/{trip_id}").json()["schedule_id"]

    response = client.post(
        "/api/trips", json={"schedule_id": schedule_id, "service_date": SERVICE_DATE}
    )

    assert response.status_code == 409


def test_trip_for_unknown_schedule_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/api/trips", json={"schedule_id": 999999, "service_date": SERVICE_DATE}
    )

    assert response.status_code == 422


def test_generate_is_idempotent(client: TestClient) -> None:
    _create_schedule(client)
    _create_schedule(client)

    first = client.post("/api/trips/generate", json={"service_date": SERVICE_DATE})
    second = client.post("/api/trips/generate", json={"service_date": SERVICE_DATE})

    assert len(first.json()) == 2
    assert second.json() == []
    listed = client.get("/api/trips", params={"service_date": SERVICE_DATE})
    assert len(listed.json()) == 2


def test_list_filters_by_status(client: TestClient, clock: Clock, trip_id: int) -> None:
    client.post(f"/api/trips/{trip_id}/check-in")

    checked_in = client.get("/api/trips", params={"status": "driver_checked_in"})
    scheduled = client.get("/api/trips", params={"status": "scheduled"})

    assert [t["id"] for t in checked_in.json()] == [trip_id]
    assert scheduled.json() == []


# ------------------------------------------------------------ happy path


def test_full_trip_lifecycle(client: TestClient, clock: Clock, trip_id: int) -> None:
    assert client.post(f"/api/trips/{trip_id}/check-in").json()["status"] == (
        "driver_checked_in"
    )

    clock.now = BEFORE_WINDOW
    arrived = _arrive(client, trip_id)
    assert arrived.status_code == 200
    assert arrived.json()["status"] == "arrived"
    assert arrived.json()["actual_arrival_at"] is not None

    clock.now = IN_WINDOW
    departed = client.post(f"/api/trips/{trip_id}/depart")
    assert departed.status_code == 200
    assert departed.json()["status"] == "departed"

    completed = client.post(
        f"/api/trips/{trip_id}/complete", json={"passenger_count": 4}
    )
    assert completed.status_code == 200
    assert completed.json()["status"] == "completed"
    assert completed.json()["passenger_count"] == 4

    events = client.get(f"/api/trips/{trip_id}/events").json()
    assert [e["event_type"] for e in events] == [
        "driver_checked_in",
        "arrived",
        "departed",
        "completed",
    ]


def test_arrival_without_check_in_is_allowed(
    client: TestClient, clock: Clock, trip_id: int
) -> None:
    assert _arrive(client, trip_id).json()["status"] == "arrived"


# ------------------------------------------------------------ geofence / privacy


def test_arrival_outside_geofence_is_rejected(
    client: TestClient, clock: Clock, trip_id: int
) -> None:
    response = _arrive(client, trip_id, point=OFFICE)  # ~13 km away

    assert response.status_code == 422
    assert "must be within 150 m" in response.json()["detail"]
    assert client.get(f"/api/trips/{trip_id}").json()["status"] == "scheduled"


def test_rejected_arrival_stores_no_location(
    client: TestClient, clock: Clock, trip_id: int
) -> None:
    _arrive(client, trip_id, point=OFFICE)

    assert client.get(f"/api/trips/{trip_id}/events").json() == []


def test_only_arrival_event_carries_location(
    client: TestClient, clock: Clock, trip_id: int
) -> None:
    client.post(f"/api/trips/{trip_id}/check-in")
    _arrive(client, trip_id, point=(PICKUP[0] + 0.0005, PICKUP[1]))  # ~55 m
    clock.now = IN_WINDOW
    client.post(f"/api/trips/{trip_id}/depart")

    events = {
        e["event_type"]: e for e in client.get(f"/api/trips/{trip_id}/events").json()
    }
    arrived = events["arrived"]
    assert arrived["location_verified"] is True
    assert arrived["latitude"] == pytest.approx(PICKUP[0] + 0.0005)
    assert arrived["details"]["distance_meters"] == pytest.approx(55.6, abs=1)
    assert arrived["details"]["minutes_before_departure"] == 20.0
    for name in ("driver_checked_in", "departed"):
        assert events[name]["latitude"] is None
        assert events[name]["longitude"] is None


def test_office_to_metro_pickup_is_the_office(client: TestClient, clock: Clock) -> None:
    schedule_id = _create_schedule(client, direction="office_to_metro")
    trip = client.post(
        "/api/trips", json={"schedule_id": schedule_id, "service_date": SERVICE_DATE}
    ).json()

    assert _arrive(client, trip["id"], point=PICKUP).status_code == 422
    assert _arrive(client, trip["id"], point=OFFICE).status_code == 200


# ------------------------------------------------------------ departure window


def test_early_departure_is_blocked_and_recorded(
    client: TestClient, clock: Clock, trip_id: int
) -> None:
    clock.now = BEFORE_WINDOW
    _arrive(client, trip_id)

    response = client.post(f"/api/trips/{trip_id}/depart")

    assert response.status_code == 409
    assert response.json()["detail"] == "Departure is not allowed before 08:28."
    assert client.get(f"/api/trips/{trip_id}").json()["status"] == "arrived"
    events = client.get(f"/api/trips/{trip_id}/events").json()
    assert events[-1]["event_type"] == "early_departure_attempt"
    assert events[-1]["details"] == {"minutes_before_departure": 10.0}


def test_departure_exactly_at_window_start_is_allowed(
    client: TestClient, clock: Clock, trip_id: int
) -> None:
    _arrive(client, trip_id)
    clock.now = datetime(2026, 12, 1, 2, 58, tzinfo=UTC)  # 08:28 IST

    assert client.post(f"/api/trips/{trip_id}/depart").status_code == 200


# ------------------------------------------------------------ invalid transitions


def test_cannot_depart_before_arrival(
    client: TestClient, clock: Clock, trip_id: int
) -> None:
    clock.now = IN_WINDOW

    response = client.post(f"/api/trips/{trip_id}/depart")

    assert response.status_code == 409
    assert "'scheduled'" in response.json()["detail"]


def test_cannot_check_in_twice(client: TestClient, clock: Clock, trip_id: int) -> None:
    client.post(f"/api/trips/{trip_id}/check-in")

    assert client.post(f"/api/trips/{trip_id}/check-in").status_code == 409


def test_cannot_complete_before_departure(
    client: TestClient, clock: Clock, trip_id: int
) -> None:
    _arrive(client, trip_id)

    assert client.post(f"/api/trips/{trip_id}/complete").status_code == 409


def test_passenger_count_over_capacity_is_rejected(
    client: TestClient, clock: Clock, trip_id: int
) -> None:
    _arrive(client, trip_id)
    clock.now = IN_WINDOW
    client.post(f"/api/trips/{trip_id}/depart")

    response = client.post(
        f"/api/trips/{trip_id}/complete", json={"passenger_count": 7}
    )

    assert response.status_code == 422
    assert client.get(f"/api/trips/{trip_id}").json()["status"] == "departed"


def test_unknown_trip_returns_404(client: TestClient, clock: Clock) -> None:
    assert client.post("/api/trips/999999/check-in").status_code == 404
    assert client.get("/api/trips/999999/events").status_code == 404


# ------------------------------------------------------------ cancellation


def test_cancel_with_reason(client: TestClient, clock: Clock, trip_id: int) -> None:
    response = client.post(
        f"/api/trips/{trip_id}/cancel", json={"reason": "Cab breakdown"}
    )

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
    events = client.get(f"/api/trips/{trip_id}/events").json()
    assert events[-1]["event_type"] == "cancelled"
    assert events[-1]["details"] == {"reason": "Cab breakdown"}


def test_cannot_cancel_departed_trip(
    client: TestClient, clock: Clock, trip_id: int
) -> None:
    _arrive(client, trip_id)
    clock.now = IN_WINDOW
    client.post(f"/api/trips/{trip_id}/depart")

    assert client.post(f"/api/trips/{trip_id}/cancel").status_code == 409
