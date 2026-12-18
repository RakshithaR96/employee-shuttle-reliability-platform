from fastapi.testclient import TestClient

from tests.test_routes_api import ROUTE

EMPLOYEE = {"employee_code": "E1001", "name": "Asha", "email": "asha@example.com"}


def _employee(client: TestClient, code: str = "E1001") -> int:
    response = client.post(
        "/api/employees",
        json={**EMPLOYEE, "employee_code": code, "email": f"{code}@example.com"},
    )
    assert response.status_code == 201
    return response.json()["id"]


def _route(client: TestClient) -> int:
    return client.post("/api/routes", json=ROUTE).json()["id"]


def test_create_and_get_employee(client: TestClient) -> None:
    created = client.post("/api/employees", json=EMPLOYEE)

    assert created.status_code == 201
    data = created.json()
    assert data["is_active"] is True
    assert client.get(f"/api/employees/{data['id']}").json() == data
    assert client.get("/api/employees").json() == [data]


def test_duplicate_employee_code_or_email_conflicts(client: TestClient) -> None:
    client.post("/api/employees", json=EMPLOYEE)

    same_code = client.post(
        "/api/employees", json={**EMPLOYEE, "email": "other@example.com"}
    )
    same_email = client.post("/api/employees", json={**EMPLOYEE, "employee_code": "X"})

    assert same_code.status_code == 409
    assert same_email.status_code == 409


def test_invalid_email_is_rejected(client: TestClient) -> None:
    response = client.post("/api/employees", json={**EMPLOYEE, "email": "asha"})

    assert response.status_code == 422


def test_unknown_employee_is_404(client: TestClient) -> None:
    assert client.get("/api/employees/999").status_code == 404


def test_subscribe_list_and_unsubscribe(client: TestClient) -> None:
    route_id = _route(client)
    first, second = _employee(client, "E1"), _employee(client, "E2")

    for employee_id in (second, first):
        response = client.post(
            f"/api/routes/{route_id}/subscribers", json={"employee_id": employee_id}
        )
        assert response.status_code == 201

    subscribers = client.get(f"/api/routes/{route_id}/subscribers").json()
    assert [e["id"] for e in subscribers] == [first, second]

    removed = client.delete(f"/api/routes/{route_id}/subscribers/{first}")
    assert removed.status_code == 204
    subscribers = client.get(f"/api/routes/{route_id}/subscribers").json()
    assert [e["id"] for e in subscribers] == [second]


def test_subscribing_twice_conflicts(client: TestClient) -> None:
    route_id, employee_id = _route(client), _employee(client)
    url = f"/api/routes/{route_id}/subscribers"

    client.post(url, json={"employee_id": employee_id})
    again = client.post(url, json={"employee_id": employee_id})

    assert again.status_code == 409


def test_subscription_needs_existing_route_and_employee(client: TestClient) -> None:
    route_id, employee_id = _route(client), _employee(client)

    no_route = client.post(
        "/api/routes/999/subscribers", json={"employee_id": employee_id}
    )
    no_employee = client.post(
        f"/api/routes/{route_id}/subscribers", json={"employee_id": 999}
    )

    assert no_route.status_code == 404
    assert no_employee.status_code == 404
    assert client.get("/api/routes/999/subscribers").status_code == 404


def test_unsubscribing_when_not_subscribed_is_404(client: TestClient) -> None:
    route_id, employee_id = _route(client), _employee(client)

    response = client.delete(f"/api/routes/{route_id}/subscribers/{employee_id}")

    assert response.status_code == 404


def test_employee_routes_lists_subscriptions(client: TestClient) -> None:
    first, second = _route(client), _route(client)
    _route(client)  # not subscribed
    employee_id = _employee(client)
    for route_id in (second, first):
        client.post(
            f"/api/routes/{route_id}/subscribers", json={"employee_id": employee_id}
        )

    routes = client.get(f"/api/employees/{employee_id}/routes").json()

    assert [r["id"] for r in routes] == [first, second]
    assert client.get("/api/employees/999/routes").status_code == 404
