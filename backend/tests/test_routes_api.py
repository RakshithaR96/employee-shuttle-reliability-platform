from fastapi.testclient import TestClient

ROUTE = {
    "name": "Pattanagere Metro to Office",
    "pickup_name": "Pattanagere Metro Station",
    "pickup_latitude": 12.9101,
    "pickup_longitude": 77.5018,
    "destination_name": "Office Campus",
    "destination_latitude": 12.9352,
    "destination_longitude": 77.6245,
}


def test_create_route_with_default_geofence(client: TestClient) -> None:
    response = client.post("/api/routes", json=ROUTE)

    assert response.status_code == 201
    data = response.json()
    assert data["id"] > 0
    assert data["pickup_name"] == "Pattanagere Metro Station"
    assert data["geofence_radius_meters"] == 150
    assert data["is_active"] is True


def test_invalid_coordinates_are_rejected(client: TestClient) -> None:
    response = client.post("/api/routes", json={**ROUTE, "pickup_latitude": 95.0})

    assert response.status_code == 422


def test_geofence_radius_bounds(client: TestClient) -> None:
    too_small = client.post("/api/routes", json={**ROUTE, "geofence_radius_meters": 5})
    too_large = client.post(
        "/api/routes", json={**ROUTE, "geofence_radius_meters": 5000}
    )

    assert too_small.status_code == 422
    assert too_large.status_code == 422


def test_list_and_get_route(client: TestClient) -> None:
    route_id = client.post("/api/routes", json=ROUTE).json()["id"]

    assert [r["id"] for r in client.get("/api/routes").json()] == [route_id]
    assert client.get(f"/api/routes/{route_id}").json()["name"] == ROUTE["name"]


def test_get_missing_route(client: TestClient) -> None:
    assert client.get("/api/routes/999999").status_code == 404
