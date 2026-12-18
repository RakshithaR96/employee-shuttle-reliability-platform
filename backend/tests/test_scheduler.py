"""Automatic reliability checks (app/services/scheduler.py)."""

import time
from datetime import UTC, date, datetime

import pytest
from fastapi.testclient import TestClient

from app.core import settings
from app.core.clock import utc_now
from app.db.session import SessionLocal
from app.main import app
from app.services import scheduler
from tests.test_exceptions_api import arrive, at
from tests.test_trips_api import SERVICE_DATE, Clock, _create_schedule


def _trip(client: TestClient) -> int:
    schedule_id = _create_schedule(client)
    return client.post(
        "/api/trips", json={"schedule_id": schedule_id, "service_date": SERVICE_DATE}
    ).json()["id"]


def test_service_dates_are_yesterday_and_today_in_service_timezone() -> None:
    # 19:00 UTC on 1 Dec is already 00:30 on 2 Dec in India.
    now = datetime(2026, 12, 1, 19, 0, tzinfo=UTC)

    assert scheduler.service_dates(now) == [date(2026, 12, 1), date(2026, 12, 2)]


def test_sweep_raises_exceptions_without_an_api_call(client: TestClient) -> None:
    trip_id = _trip(client)

    raised = scheduler.run_checks_once(SessionLocal, at(3, 15))  # 08:45 IST

    assert raised == 1
    assert client.get(f"/api/trips/{trip_id}").json()["status"] == "missed"
    assert scheduler.run_checks_once(SessionLocal, at(3, 16)) == 0


def test_sweep_after_midnight_still_checks_yesterday(client: TestClient) -> None:
    trip_id = _trip(client)
    clock = Clock()  # 08:10 IST on 1 Dec
    app.dependency_overrides[utc_now] = clock
    client.post(f"/api/trips/{trip_id}/check-in")
    arrive(client, trip_id)
    clock.now = at(2, 59)  # 08:29 IST, inside the departure window
    client.post(f"/api/trips/{trip_id}/depart")
    app.dependency_overrides.pop(utc_now)

    # 00:30 IST on 2 Dec: the trip from 1 Dec was never completed.
    raised = scheduler.run_checks_once(
        SessionLocal, datetime(2026, 12, 1, 19, 0, tzinfo=UTC)
    )

    assert raised == 1
    feed = client.get("/api/exceptions", params={"service_date": SERVICE_DATE}).json()
    assert [e["type"] for e in feed][0] == "trip_not_completed"


def test_app_runs_sweeps_in_the_background(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[datetime] = []
    monkeypatch.setattr(settings, "RELIABILITY_CHECK_INTERVAL_SECONDS", 0.01)
    monkeypatch.setattr(
        scheduler, "run_checks_once", lambda factory, now: calls.append(now) or 0
    )

    with TestClient(app):
        deadline = time.monotonic() + 2
        while len(calls) < 2 and time.monotonic() < deadline:
            time.sleep(0.01)

    assert len(calls) >= 2


def test_failed_sweep_is_retried(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[int] = []

    def flaky(factory: object, now: datetime) -> int:
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("database briefly unavailable")
        return 0

    monkeypatch.setattr(settings, "RELIABILITY_CHECK_INTERVAL_SECONDS", 0.01)
    monkeypatch.setattr(scheduler, "run_checks_once", flaky)

    with TestClient(app):
        deadline = time.monotonic() + 2
        while len(calls) < 2 and time.monotonic() < deadline:
            time.sleep(0.01)

    assert len(calls) >= 2


def test_zero_interval_disables_background_sweeps(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[int] = []
    monkeypatch.setattr(settings, "RELIABILITY_CHECK_INTERVAL_SECONDS", 0)
    monkeypatch.setattr(scheduler, "run_checks_once", lambda *a: calls.append(1) or 0)

    with TestClient(app):
        time.sleep(0.05)

    assert calls == []
