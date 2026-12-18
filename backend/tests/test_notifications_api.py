"""Notifications created from trip events, and the HR / employee inboxes.

The trip departs at 08:30 IST (03:00 UTC) from "Pattanagere Metro" on the
"Metro to Office" route; the test clock starts at 08:10 IST.
"""

from collections.abc import Generator
from dataclasses import dataclass

import pytest
from fastapi.testclient import TestClient

from app.core.clock import utc_now
from app.main import app
from tests.test_exceptions_api import arrive, at, evaluate
from tests.test_trips_api import SERVICE_DATE, Clock, _create_schedule


@dataclass
class Setup:
    trip_id: int
    route_id: int
    riders: list[int]


@pytest.fixture()
def clock(client: TestClient) -> Generator[Clock]:
    fake = Clock()
    app.dependency_overrides[utc_now] = fake
    yield fake
    app.dependency_overrides.pop(utc_now, None)


def _employee(client: TestClient, code: str) -> int:
    return client.post(
        "/api/employees",
        json={"employee_code": code, "name": code, "email": f"{code}@example.com"},
    ).json()["id"]


@pytest.fixture()
def setup(client: TestClient, clock: Clock) -> Setup:
    schedule_id = _create_schedule(client)
    route_id = client.get(f"/api/schedules/{schedule_id}").json()["route_id"]
    trip_id = client.post(
        "/api/trips", json={"schedule_id": schedule_id, "service_date": SERVICE_DATE}
    ).json()["id"]
    riders = [_employee(client, "E1"), _employee(client, "E2")]
    for employee_id in riders:
        client.post(
            f"/api/routes/{route_id}/subscribers", json={"employee_id": employee_id}
        )
    return Setup(trip_id, route_id, riders)


def inbox(client: TestClient, employee_id: int, **params: str) -> list[dict]:
    response = client.get(f"/api/notifications/employees/{employee_id}", params=params)
    assert response.status_code == 200
    return response.json()


def hr(client: TestClient, **params: str) -> list[dict]:
    response = client.get("/api/notifications/hr", params=params)
    assert response.status_code == 200
    return response.json()


def kinds(notifications: list[dict]) -> list[str]:
    return [n["kind"] for n in notifications]


# ------------------------------------------------------------ employees


def test_check_in_confirms_the_trip_to_every_rider(
    client: TestClient, setup: Setup
) -> None:
    client.post(f"/api/trips/{setup.trip_id}/check-in")

    for employee_id in setup.riders:
        [notification] = inbox(client, employee_id)
        assert notification["kind"] == "trip_confirmed"
        assert notification["audience"] == "employee"
        assert notification["employee_id"] == employee_id
        assert notification["trip_id"] == setup.trip_id
        assert notification["read_at"] is None
        assert notification["message"] == (
            "Your 08:30 shuttle from Pattanagere Metro is confirmed: "
            "the driver has checked in."
        )
    assert hr(client) == []


def test_only_subscribers_of_the_route_are_notified(
    client: TestClient, setup: Setup
) -> None:
    outsider = _employee(client, "E3")
    client.delete(f"/api/routes/{setup.route_id}/subscribers/{setup.riders[1]}")

    client.post(f"/api/trips/{setup.trip_id}/check-in")

    assert kinds(inbox(client, setup.riders[0])) == ["trip_confirmed"]
    assert inbox(client, setup.riders[1]) == []
    assert inbox(client, outsider) == []


def test_trip_without_subscribers_still_works(client: TestClient, clock: Clock) -> None:
    schedule_id = _create_schedule(client)
    trip_id = client.post(
        "/api/trips", json={"schedule_id": schedule_id, "service_date": SERVICE_DATE}
    ).json()["id"]

    assert client.post(f"/api/trips/{trip_id}/check-in").status_code == 200


def test_cab_arrived(client: TestClient, setup: Setup) -> None:
    client.post(f"/api/trips/{setup.trip_id}/check-in")
    arrive(client, setup.trip_id)

    latest = inbox(client, setup.riders[0])[0]
    assert latest["kind"] == "cab_arrived"
    assert latest["message"] == (
        "Your shuttle has arrived at Pattanagere Metro and leaves at 08:30."
    )


def test_cancellation_includes_the_reason(client: TestClient, setup: Setup) -> None:
    client.post(f"/api/trips/{setup.trip_id}/cancel", json={"reason": "Public holiday"})

    [notification] = inbox(client, setup.riders[0])
    assert notification["kind"] == "trip_cancelled"
    assert notification["message"] == (
        "Your 08:30 shuttle from Pattanagere Metro on 2026-12-01 is cancelled: "
        "Public holiday."
    )


def test_cancellation_without_reason(client: TestClient, setup: Setup) -> None:
    client.post(f"/api/trips/{setup.trip_id}/cancel", json={})

    assert inbox(client, setup.riders[0])[0]["message"].endswith("is cancelled.")


def test_delay_notifies_riders_not_hr(
    client: TestClient, clock: Clock, setup: Setup
) -> None:
    client.post(f"/api/trips/{setup.trip_id}/check-in")
    clock.now = at(3, 3)
    evaluate(client)

    assert kinds(inbox(client, setup.riders[0])) == ["delay", "trip_confirmed"]
    assert hr(client) == []


def test_completing_a_trip_sends_nothing(
    client: TestClient, clock: Clock, setup: Setup
) -> None:
    client.post(f"/api/trips/{setup.trip_id}/check-in")
    arrive(client, setup.trip_id)
    clock.now = at(2, 59)
    client.post(f"/api/trips/{setup.trip_id}/depart")
    client.post(f"/api/trips/{setup.trip_id}/complete")

    assert kinds(inbox(client, setup.riders[0])) == ["cab_arrived", "trip_confirmed"]
    assert hr(client) == []


# ------------------------------------------------------------ HR


def test_missed_pickup_alerts_hr_and_riders(
    client: TestClient, clock: Clock, setup: Setup
) -> None:
    client.post(f"/api/trips/{setup.trip_id}/check-in")
    clock.now = at(3, 15)
    evaluate(client)

    assert kinds(inbox(client, setup.riders[0])) == ["pickup_missed", "trip_confirmed"]
    [alert] = hr(client)
    assert alert["kind"] == "missed_pickup"
    assert alert["audience"] == "hr"
    assert alert["employee_id"] is None
    assert alert["message"] == (
        "Missed pickup: the 08:30 Metro to Office trip did not reach "
        "Pattanagere Metro (2026-12-01)."
    )


def test_driver_not_checked_in(client: TestClient, clock: Clock, setup: Setup) -> None:
    clock.now = at(2, 55)
    evaluate(client)

    [alert] = hr(client)
    assert alert["kind"] == "driver_not_checked_in"
    assert alert["message"] == (
        "Driver has not checked in for the 08:30 Metro to Office trip "
        "(2026-12-01); departure in 5 min."
    )
    assert inbox(client, setup.riders[0]) == []


def test_early_departure_attempt(client: TestClient, setup: Setup) -> None:
    client.post(f"/api/trips/{setup.trip_id}/check-in")
    arrive(client, setup.trip_id)
    client.post(f"/api/trips/{setup.trip_id}/depart")  # 08:10 IST, blocked

    [alert] = hr(client)
    assert alert["kind"] == "early_departure_attempt"
    assert alert["message"] == (
        "Early departure blocked on the 08:30 Metro to Office trip "
        "(2026-12-01): 20 min early."
    )


def test_small_late_arrival_is_not_escalated(
    client: TestClient, clock: Clock, setup: Setup
) -> None:
    client.post(f"/api/trips/{setup.trip_id}/check-in")
    clock.now = at(3, 5)  # 5 min late
    arrive(client, setup.trip_id)
    evaluate(client)

    assert hr(client) == []


def test_significant_late_arrival_is_escalated(
    client: TestClient, clock: Clock, setup: Setup
) -> None:
    client.post(f"/api/trips/{setup.trip_id}/check-in")
    clock.now = at(3, 12)  # 12 min late
    arrive(client, setup.trip_id)
    evaluate(client)

    [alert] = hr(client)
    assert alert["kind"] == "significant_delay"
    assert alert["message"] == (
        "Significant delay: the 08:30 Metro to Office cab reached "
        "Pattanagere Metro 12 min late (2026-12-01)."
    )


def test_trip_not_completed(client: TestClient, clock: Clock, setup: Setup) -> None:
    client.post(f"/api/trips/{setup.trip_id}/check-in")
    arrive(client, setup.trip_id)
    clock.now = at(2, 59)
    client.post(f"/api/trips/{setup.trip_id}/depart")
    clock.now = at(4, 59)
    evaluate(client)

    [alert] = hr(client)
    assert alert["kind"] == "trip_not_completed"
    assert alert["message"] == (
        "The 08:30 Metro to Office trip (2026-12-01) has not been completed "
        "120 min after departure."
    )


def test_repeated_sweeps_do_not_duplicate_notifications(
    client: TestClient, clock: Clock, setup: Setup
) -> None:
    clock.now = at(2, 55)
    evaluate(client)
    clock.now = at(2, 57)
    evaluate(client)

    assert len(hr(client)) == 1


# ------------------------------------------------------------ reading


def test_mark_read_and_unread_filter(
    client: TestClient, clock: Clock, setup: Setup
) -> None:
    client.post(f"/api/trips/{setup.trip_id}/check-in")
    arrive(client, setup.trip_id)
    rider = setup.riders[0]
    newest, older = inbox(client, rider)

    clock.now = at(2, 45)
    read = client.post(f"/api/notifications/{older['id']}/read")
    assert read.status_code == 200
    assert read.json()["read_at"] is not None

    clock.now = at(2, 50)
    again = client.post(f"/api/notifications/{older['id']}/read").json()
    assert again["read_at"] == read.json()["read_at"]

    assert [n["id"] for n in inbox(client, rider, unread="true")] == [newest["id"]]
    assert len(inbox(client, setup.riders[1], unread="true")) == 2


def test_unknown_ids_are_404(client: TestClient) -> None:
    assert client.get("/api/notifications/employees/999").status_code == 404
    assert client.post("/api/notifications/999/read").status_code == 404


def test_office_to_metro_trip_names_the_office_pickup(
    client: TestClient, clock: Clock
) -> None:
    schedule_id = _create_schedule(client, direction="office_to_metro")
    route_id = client.get(f"/api/schedules/{schedule_id}").json()["route_id"]
    trip_id = client.post(
        "/api/trips", json={"schedule_id": schedule_id, "service_date": SERVICE_DATE}
    ).json()["id"]
    rider = _employee(client, "E9")
    client.post(f"/api/routes/{route_id}/subscribers", json={"employee_id": rider})

    client.post(f"/api/trips/{trip_id}/check-in")

    assert inbox(client, rider)[0]["message"] == (
        "Your 08:30 shuttle from Office is confirmed: the driver has checked in."
    )
