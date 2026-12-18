"""Reliability rules and the HR exceptions feed.

Every trip here departs at 08:30 IST (03:00 UTC) with the default thresholds:
check-in due 08:25, delayed / late arrival after 08:32, pickup missed at 08:45, and
completion due two hours after departure.
"""

from collections.abc import Generator
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.core.clock import utc_now
from app.main import app
from tests.test_trips_api import PICKUP, SERVICE_DATE, Clock, _create_schedule


def at(hour: int, minute: int) -> datetime:
    """A UTC time on the service date (IST = UTC + 5:30)."""
    return datetime(2026, 12, 1, hour, minute, tzinfo=UTC)


@pytest.fixture()
def clock(client: TestClient) -> Generator[Clock]:
    fake = Clock()
    app.dependency_overrides[utc_now] = fake
    yield fake
    app.dependency_overrides.pop(utc_now, None)


@pytest.fixture()
def trip_id(client: TestClient) -> int:
    schedule_id = _create_schedule(client)
    return client.post(
        "/api/trips", json={"schedule_id": schedule_id, "service_date": SERVICE_DATE}
    ).json()["id"]


def evaluate(client: TestClient) -> list[dict]:
    response = client.post(
        "/api/exceptions/evaluate", json={"service_date": SERVICE_DATE}
    )
    assert response.status_code == 200
    return response.json()


def arrive(client: TestClient, trip_id: int) -> None:
    response = client.post(
        f"/api/trips/{trip_id}/arrive",
        json={"latitude": PICKUP[0], "longitude": PICKUP[1]},
    )
    assert response.status_code == 200


def types(exceptions: list[dict]) -> list[str]:
    return [e["type"] for e in exceptions]


# ------------------------------------------------------------ missing check-in


def test_nothing_is_raised_before_check_in_is_due(
    client: TestClient, clock: Clock, trip_id: int
) -> None:
    clock.now = at(2, 54)  # 08:24 IST

    assert evaluate(client) == []


def test_missing_check_in_raises_a_warning_once(
    client: TestClient, clock: Clock, trip_id: int
) -> None:
    clock.now = at(2, 55)  # 08:25 IST

    raised = evaluate(client)

    assert len(raised) == 1
    assert raised[0]["type"] == "missing_check_in"
    assert raised[0]["severity"] == "warning"
    assert raised[0]["trip_id"] == trip_id
    assert raised[0]["details"] == {"minutes_to_departure": 5.0}

    clock.now = at(2, 57)
    assert evaluate(client) == []
    assert len(client.get("/api/exceptions").json()) == 1


def test_checked_in_trip_has_no_missing_check_in(
    client: TestClient, clock: Clock, trip_id: int
) -> None:
    client.post(f"/api/trips/{trip_id}/check-in")
    clock.now = at(2, 56)

    assert evaluate(client) == []


def test_exception_joins_the_trip_audit_trail(
    client: TestClient, clock: Clock, trip_id: int
) -> None:
    clock.now = at(2, 55)
    evaluate(client)

    events = client.get(f"/api/trips/{trip_id}/events").json()

    assert types([{"type": e["event_type"]} for e in events]) == ["missing_check_in"]
    assert events[0]["latitude"] is None


# ------------------------------------------------------------ delay detected


def test_no_delay_within_grace(client: TestClient, clock: Clock, trip_id: int) -> None:
    client.post(f"/api/trips/{trip_id}/check-in")
    clock.now = at(3, 2)  # 08:32 IST

    assert evaluate(client) == []


def test_delay_detected_once_cab_is_past_grace(
    client: TestClient, clock: Clock, trip_id: int
) -> None:
    client.post(f"/api/trips/{trip_id}/check-in")
    clock.now = at(3, 3)  # 08:33 IST

    raised = evaluate(client)

    assert types(raised) == ["delay_detected"]
    assert raised[0]["severity"] == "warning"
    assert raised[0]["details"] == {"minutes_after_departure": 3.0}
    clock.now = at(3, 5)
    assert evaluate(client) == []


def test_delay_then_missed_pickup(
    client: TestClient, clock: Clock, trip_id: int
) -> None:
    client.post(f"/api/trips/{trip_id}/check-in")
    clock.now = at(3, 3)
    evaluate(client)
    clock.now = at(3, 15)
    evaluate(client)

    assert types(client.get("/api/exceptions").json()) == [
        "missed_pickup",
        "delay_detected",
    ]


# ------------------------------------------------------------ late arrival


def test_arrival_within_grace_is_not_late(
    client: TestClient, clock: Clock, trip_id: int
) -> None:
    client.post(f"/api/trips/{trip_id}/check-in")
    clock.now = at(3, 2)  # 08:32 IST, exactly at the end of the grace period
    arrive(client, trip_id)

    assert evaluate(client) == []


def test_late_arrival_raises_a_warning(
    client: TestClient, clock: Clock, trip_id: int
) -> None:
    client.post(f"/api/trips/{trip_id}/check-in")
    clock.now = at(3, 5)  # 08:35 IST
    arrive(client, trip_id)

    raised = evaluate(client)

    assert types(raised) == ["late_arrival"]
    assert raised[0]["severity"] == "warning"
    assert raised[0]["details"] == {"minutes_late": 5.0}
    assert evaluate(client) == []


# ------------------------------------------------------------ missed pickup


def test_missed_pickup_raises_an_alert_and_marks_the_trip_missed(
    client: TestClient, clock: Clock, trip_id: int
) -> None:
    client.post(f"/api/trips/{trip_id}/check-in")
    clock.now = at(3, 15)  # 08:45 IST

    raised = evaluate(client)

    assert types(raised) == ["missed_pickup"]
    assert raised[0]["severity"] == "alert"
    assert raised[0]["details"] == {
        "previous_status": "driver_checked_in",
        "minutes_after_departure": 15.0,
    }
    assert client.get(f"/api/trips/{trip_id}").json()["status"] == "missed"


def test_missed_pickup_does_not_also_warn_about_check_in(
    client: TestClient, clock: Clock, trip_id: int
) -> None:
    clock.now = at(3, 20)  # first sweep of the day runs late

    assert types(evaluate(client)) == ["missed_pickup"]


def test_missed_pickup_after_an_earlier_warning(
    client: TestClient, clock: Clock, trip_id: int
) -> None:
    clock.now = at(2, 56)
    evaluate(client)
    clock.now = at(3, 15)
    evaluate(client)

    assert types(client.get("/api/exceptions").json()) == [
        "missed_pickup",
        "missing_check_in",
    ]


def test_missed_trip_cannot_be_arrived(
    client: TestClient, clock: Clock, trip_id: int
) -> None:
    clock.now = at(3, 15)
    evaluate(client)

    response = client.post(
        f"/api/trips/{trip_id}/arrive",
        json={"latitude": PICKUP[0], "longitude": PICKUP[1]},
    )

    assert response.status_code == 409


def test_cancelled_trip_raises_nothing(
    client: TestClient, clock: Clock, trip_id: int
) -> None:
    client.post(f"/api/trips/{trip_id}/cancel", json={"reason": "Holiday"})
    clock.now = at(3, 30)

    assert evaluate(client) == []
    assert client.get(f"/api/trips/{trip_id}").json()["status"] == "cancelled"


# ------------------------------------------------------------ trip not completed


def test_trip_not_completed_raises_an_alert(
    client: TestClient, clock: Clock, trip_id: int
) -> None:
    client.post(f"/api/trips/{trip_id}/check-in")
    arrive(client, trip_id)
    clock.now = at(2, 59)
    client.post(f"/api/trips/{trip_id}/depart")

    clock.now = at(4, 58)  # 1 h 59 min after departure
    assert evaluate(client) == []

    clock.now = at(4, 59)
    raised = evaluate(client)
    assert types(raised) == ["trip_not_completed"]
    assert raised[0]["details"] == {"minutes_since_departure": 120.0}


def test_completed_trip_raises_nothing(
    client: TestClient, clock: Clock, trip_id: int
) -> None:
    client.post(f"/api/trips/{trip_id}/check-in")
    arrive(client, trip_id)
    clock.now = at(2, 59)
    client.post(f"/api/trips/{trip_id}/depart")
    client.post(f"/api/trips/{trip_id}/complete")

    clock.now = at(6, 0)
    assert evaluate(client) == []


# ------------------------------------------------------------ the HR feed


def test_feed_includes_early_departure_attempts(
    client: TestClient, clock: Clock, trip_id: int
) -> None:
    client.post(f"/api/trips/{trip_id}/check-in")
    arrive(client, trip_id)
    client.post(f"/api/trips/{trip_id}/depart")  # 08:10 IST, blocked

    feed = client.get("/api/exceptions").json()

    assert types(feed) == ["early_departure_attempt"]
    assert feed[0]["severity"] == "alert"


def test_feed_filters(client: TestClient, clock: Clock, trip_id: int) -> None:
    other_schedule = _create_schedule(client)
    client.post(
        "/api/trips", json={"schedule_id": other_schedule, "service_date": SERVICE_DATE}
    )
    client.post(f"/api/trips/{trip_id}/check-in")
    clock.now = at(2, 56)
    evaluate(client)  # the other trip: missing check-in
    clock.now = at(3, 15)
    evaluate(client)  # both trips: missed pickup

    def feed(**params: str) -> list[str]:
        return types(client.get("/api/exceptions", params=params).json())

    assert sorted(feed()) == ["missed_pickup", "missed_pickup", "missing_check_in"]
    assert feed(severity="warning") == ["missing_check_in"]
    assert feed(type="missed_pickup") == ["missed_pickup", "missed_pickup"]
    assert feed(severity="warning", type="missed_pickup") == []
    assert len(feed(service_date=SERVICE_DATE)) == 3
    assert feed(service_date="2026-12-02") == []


def test_evaluate_defaults_to_today_in_service_timezone(
    client: TestClient, clock: Clock, trip_id: int
) -> None:
    clock.now = at(3, 15)

    response = client.post("/api/exceptions/evaluate")

    assert types(response.json()) == ["missed_pickup"]
    assert response.json()[0]["service_date"] == SERVICE_DATE


def test_invalid_filter_is_rejected(client: TestClient) -> None:
    assert client.get("/api/exceptions", params={"severity": "panic"}).status_code == (
        422
    )
