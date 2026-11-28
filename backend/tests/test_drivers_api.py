from fastapi.testclient import TestClient

DRIVER = {"name": "Ravi Kumar", "phone": "+91 98450 00001"}


def test_create_driver(client: TestClient) -> None:
    response = client.post("/api/drivers", json=DRIVER)

    assert response.status_code == 201
    data = response.json()
    assert data["id"] > 0
    assert data["name"] == "Ravi Kumar"
    assert data["phone"] == "+91 98450 00001"
    assert data["employee_or_vendor_id"] is None
    assert data["is_active"] is True


def test_duplicate_phone_is_rejected(client: TestClient) -> None:
    assert client.post("/api/drivers", json=DRIVER).status_code == 201

    response = client.post("/api/drivers", json={**DRIVER, "name": "Someone Else"})

    assert response.status_code == 409


def test_invalid_phone_is_rejected(client: TestClient) -> None:
    response = client.post("/api/drivers", json={**DRIVER, "phone": "call me"})

    assert response.status_code == 422


def test_list_and_get_driver(client: TestClient) -> None:
    driver_id = client.post("/api/drivers", json=DRIVER).json()["id"]

    listed = client.get("/api/drivers")
    fetched = client.get(f"/api/drivers/{driver_id}")

    assert listed.status_code == 200
    assert [d["id"] for d in listed.json()] == [driver_id]
    assert fetched.status_code == 200
    assert fetched.json()["id"] == driver_id


def test_get_missing_driver(client: TestClient) -> None:
    assert client.get("/api/drivers/999999").status_code == 404
