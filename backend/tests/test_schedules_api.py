import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update

from app.db.session import SessionLocal
from app.models.cab import Cab

ROUTE = {
    "name": "Metro to Office",
    "pickup_name": "Metro Station",
    "pickup_latitude": 12.91,
    "pickup_longitude": 77.50,
    "destination_name": "Office",
    "destination_latitude": 12.93,
    "destination_longitude": 77.62,
}


@pytest.fixture()
def refs(client: TestClient) -> dict[str, int]:
    """Create one route, cab and driver to schedule against."""
    route = client.post("/api/routes", json=ROUTE).json()
    cab = client.post(
        "/api/cabs",
        json={"registration_number": "KA05SC0001", "display_name": "Shuttle A"},
    ).json()
    driver = client.post(
        "/api/drivers", json={"name": "Driver A", "phone": "9845000099"}
    ).json()
    return {"route_id": route["id"], "cab_id": cab["id"], "driver_id": driver["id"]}


def _payload(refs: dict[str, int], **overrides: object) -> dict[str, object]:
    return {
        **refs,
        "direction": "metro_to_office",
        "scheduled_departure": "08:30:00",
        **overrides,
    }


def test_create_schedule(client: TestClient, refs: dict[str, int]) -> None:
    response = client.post("/api/schedules", json=_payload(refs))

    assert response.status_code == 201
    data = response.json()
    assert data["route_id"] == refs["route_id"]
    assert data["direction"] == "metro_to_office"
    assert data["scheduled_departure"] == "08:30:00"
    assert data["early_departure_tolerance_minutes"] == 2
    assert data["late_checkin_threshold_minutes"] == 5
    assert data["is_active"] is True


def test_invalid_direction_is_rejected(
    client: TestClient, refs: dict[str, int]
) -> None:
    response = client.post("/api/schedules", json=_payload(refs, direction="sideways"))

    assert response.status_code == 422


@pytest.mark.parametrize("field", ["route_id", "cab_id", "driver_id"])
def test_unknown_reference_is_rejected(
    client: TestClient, refs: dict[str, int], field: str
) -> None:
    response = client.post("/api/schedules", json=_payload(refs, **{field: 999999}))

    assert response.status_code == 422
    assert "does not exist" in response.json()["detail"]


def test_inactive_cab_is_rejected(client: TestClient, refs: dict[str, int]) -> None:
    with SessionLocal() as db:
        db.execute(update(Cab).where(Cab.id == refs["cab_id"]).values(is_active=False))
        db.commit()

    response = client.post("/api/schedules", json=_payload(refs))

    assert response.status_code == 422
    assert "inactive" in response.json()["detail"]


def test_list_schedules_sorted_and_filtered(
    client: TestClient, refs: dict[str, int]
) -> None:
    late = client.post(
        "/api/schedules", json=_payload(refs, scheduled_departure="18:00:00")
    ).json()
    early = client.post(
        "/api/schedules", json=_payload(refs, scheduled_departure="08:00:00")
    ).json()
    other_route = client.post("/api/routes", json={**ROUTE, "name": "Other"}).json()

    all_ids = [s["id"] for s in client.get("/api/schedules").json()]
    filtered = client.get(
        "/api/schedules", params={"route_id": other_route["id"]}
    ).json()

    assert all_ids == [early["id"], late["id"]]
    assert filtered == []


def test_get_schedule_and_missing(client: TestClient, refs: dict[str, int]) -> None:
    schedule_id = client.post("/api/schedules", json=_payload(refs)).json()["id"]

    assert client.get(f"/api/schedules/{schedule_id}").status_code == 200
    assert client.get("/api/schedules/999999").status_code == 404
