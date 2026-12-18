"""Employee incident reports and HR resolving them.

The trip departs at 08:30 IST from "Pattanagere Metro" on the "Metro to
Office" route; the test clock starts at 08:10 IST (02:40 UTC).
"""

from collections.abc import Generator
from dataclasses import dataclass

import pytest
from fastapi.testclient import TestClient

from app.core.clock import utc_now
from app.main import app
from tests.test_exceptions_api import at
from tests.test_trips_api import SERVICE_DATE, Clock, _create_schedule


@dataclass
class Setup:
    trip_id: int
    rider: int
    other_rider: int


@pytest.fixture()
def clock(client: TestClient) -> Generator[Clock]:
    fake = Clock()
    app.dependency_overrides[utc_now] = fake
    yield fake
    app.dependency_overrides.pop(utc_now, None)


def _employee(client: TestClient, code: str) -> int:
    return client.post(
        "/api/employees",
        json={"employee_code": code, "name": f"Name {code}", "email": f"{code}@x.io"},
    ).json()["id"]


@pytest.fixture()
def setup(client: TestClient, clock: Clock) -> Setup:
    schedule_id = _create_schedule(client)
    route_id = client.get(f"/api/schedules/{schedule_id}").json()["route_id"]
    trip_id = client.post(
        "/api/trips", json={"schedule_id": schedule_id, "service_date": SERVICE_DATE}
    ).json()["id"]
    rider, other_rider = _employee(client, "E1"), _employee(client, "E2")
    for employee_id in (rider, other_rider):
        client.post(
            f"/api/routes/{route_id}/subscribers", json={"employee_id": employee_id}
        )
    return Setup(trip_id, rider, other_rider)


def report(client: TestClient, trip_id: int, employee_id: int, **extra: object):
    return client.post(
        f"/api/trips/{trip_id}/incidents",
        json={"employee_id": employee_id, "category": "cab_did_not_arrive", **extra},
    )


def test_rider_reports_an_incident(client: TestClient, setup: Setup) -> None:
    response = report(client, setup.trip_id, setup.rider, description="Waited 20 min")

    assert response.status_code == 201
    incident = response.json()
    assert incident["trip_id"] == setup.trip_id
    assert incident["service_date"] == SERVICE_DATE
    assert incident["employee_id"] == setup.rider
    assert incident["employee_name"] == "Name E1"
    assert incident["category"] == "cab_did_not_arrive"
    assert incident["description"] == "Waited 20 min"
    assert incident["status"] == "open"
    assert incident["resolved_at"] is None


def test_report_joins_the_trip_timeline_and_hr_feeds(
    client: TestClient, setup: Setup
) -> None:
    incident_id = report(
        client, setup.trip_id, setup.rider, description="Waited 20 min"
    ).json()["id"]

    [event] = client.get(f"/api/trips/{setup.trip_id}/events").json()
    assert event["event_type"] == "issue_reported"
    assert event["details"] == {
        "incident_id": incident_id,
        "category": "cab_did_not_arrive",
        "description": "Waited 20 min",
    }
    assert event["latitude"] is None

    [exception] = client.get("/api/exceptions").json()
    assert exception["type"] == "issue_reported"
    assert exception["severity"] == "warning"

    [alert] = client.get("/api/notifications/hr").json()
    assert alert["kind"] == "incident_reported"
    assert alert["message"] == (
        "Rider report on the 08:30 Metro to Office trip (2026-12-01): "
        'Cab did not arrive – "Waited 20 min"'
    )


def test_report_does_not_notify_other_riders(client: TestClient, setup: Setup) -> None:
    report(client, setup.trip_id, setup.rider)

    assert client.get(f"/api/notifications/employees/{setup.other_rider}").json() == []


def test_only_riders_of_the_route_can_report(client: TestClient, setup: Setup) -> None:
    outsider = _employee(client, "E3")

    response = report(client, setup.trip_id, outsider)

    assert response.status_code == 403
    assert client.get("/api/incidents").json() == []


def test_same_problem_cannot_be_reported_twice(
    client: TestClient, setup: Setup
) -> None:
    report(client, setup.trip_id, setup.rider)

    again = report(client, setup.trip_id, setup.rider)
    different = report(client, setup.trip_id, setup.rider, category="cab_late")
    other_rider = report(client, setup.trip_id, setup.other_rider)

    assert again.status_code == 409
    assert different.status_code == 201
    assert other_rider.status_code == 201
    assert len(client.get("/api/incidents").json()) == 3


def test_unknown_trip_employee_or_category(client: TestClient, setup: Setup) -> None:
    assert report(client, 999, setup.rider).status_code == 404
    assert report(client, setup.trip_id, 999).status_code == 404
    bad = report(client, setup.trip_id, setup.rider, category="aliens")
    assert bad.status_code == 422
    too_long = report(client, setup.trip_id, setup.rider, description="x" * 501)
    assert too_long.status_code == 422


def test_resolve_notifies_only_the_reporter(
    client: TestClient, clock: Clock, setup: Setup
) -> None:
    incident_id = report(client, setup.trip_id, setup.rider).json()["id"]
    clock.now = at(4, 0)

    response = client.post(
        f"/api/incidents/{incident_id}/resolve",
        json={"note": "Driver warned; backup cab added."},
    )

    assert response.status_code == 200
    resolved = response.json()
    assert resolved["status"] == "resolved"
    assert resolved["resolution_note"] == "Driver warned; backup cab added."
    assert resolved["resolved_at"] is not None

    [notification] = client.get(f"/api/notifications/employees/{setup.rider}").json()
    assert notification["kind"] == "incident_resolved"
    assert notification["message"] == (
        "Your report about the 08:30 shuttle on 2026-12-01 (cab did not arrive) "
        "has been resolved: Driver warned; backup cab added."
    )
    assert client.get(f"/api/notifications/employees/{setup.other_rider}").json() == []

    events = client.get(f"/api/trips/{setup.trip_id}/events").json()
    assert [e["event_type"] for e in events] == ["issue_reported", "incident_resolved"]


def test_resolve_without_note(client: TestClient, setup: Setup) -> None:
    incident_id = report(client, setup.trip_id, setup.rider).json()["id"]

    response = client.post(f"/api/incidents/{incident_id}/resolve")

    assert response.status_code == 200
    [notification] = client.get(f"/api/notifications/employees/{setup.rider}").json()
    assert notification["message"].endswith("has been resolved.")


def test_resolve_twice_or_unknown(client: TestClient, setup: Setup) -> None:
    incident_id = report(client, setup.trip_id, setup.rider).json()["id"]
    client.post(f"/api/incidents/{incident_id}/resolve", json={})

    assert client.post(f"/api/incidents/{incident_id}/resolve").status_code == 409
    assert client.post("/api/incidents/999/resolve").status_code == 404


def test_long_description_is_clipped_in_the_notification(
    client: TestClient, setup: Setup
) -> None:
    report(client, setup.trip_id, setup.rider, description="x" * 500)

    [alert] = client.get("/api/notifications/hr").json()
    assert len(alert["message"]) == 255
    assert alert["message"].endswith("…")


def test_list_filters(client: TestClient, clock: Clock, setup: Setup) -> None:
    first = report(client, setup.trip_id, setup.rider).json()["id"]
    clock.now = at(2, 45)
    second = report(client, setup.trip_id, setup.other_rider).json()["id"]
    client.post(f"/api/incidents/{first}/resolve")

    def ids(**params: object) -> list[int]:
        return [i["id"] for i in client.get("/api/incidents", params=params).json()]

    assert ids() == [second, first]
    assert ids(status="open") == [second]
    assert ids(status="resolved") == [first]
    assert ids(employee_id=setup.rider) == [first]
    assert ids(trip_id=setup.trip_id) == [second, first]
    assert ids(service_date=SERVICE_DATE) == [second, first]
    assert ids(service_date="2026-12-02") == []
    assert client.get("/api/incidents", params={"status": "maybe"}).status_code == 422
