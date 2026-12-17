from collections.abc import Iterator
from datetime import date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.main import create_app, membership_is_active
from app.models import Membership, Plan


@pytest.fixture
def client(tmp_path) -> Iterator[TestClient]:
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}")
    with TestClient(app) as test_client:
        yield test_client


def register(client: TestClient, phone: str = "+79991234567") -> int:
    response = client.post("/clients", json={"name": "Алексей", "phone": phone})
    assert response.status_code == 201
    return response.json()["id"]


def test_duplicate_phone_returns_conflict(client: TestClient):
    register(client)

    response = client.post("/clients", json={"name": "Другой", "phone": "+79991234567"})

    assert response.status_code == 409


def test_visit_consumes_last_session_then_is_rejected(client: TestClient):
    client_id = register(client)
    bought = client.post(f"/clients/{client_id}/memberships", json={"plan_id": 1})
    assert bought.status_code == 201

    visit = client.post(f"/clients/{client_id}/visits")
    rejected = client.post(f"/clients/{client_id}/visits")

    assert visit.status_code == 201
    assert visit.json()["remaining_visits"] == 0
    assert rejected.status_code == 400
    assert rejected.json()["detail"] == "Нет активного абонемента"


def test_unlimited_membership_does_not_consume_sessions(client: TestClient):
    client_id = register(client)
    bought = client.post(f"/clients/{client_id}/memberships", json={"plan_id": 3})

    first = client.post(f"/clients/{client_id}/visits")
    second = client.post(f"/clients/{client_id}/visits")

    assert bought.status_code == 201
    assert bought.json()["remaining_visits"] is None
    assert first.status_code == second.status_code == 201
    assert first.json()["remaining_visits"] is None
    assert second.json()["remaining_visits"] is None


def test_cannot_buy_second_active_membership(client: TestClient):
    client_id = register(client)
    first = client.post(f"/clients/{client_id}/memberships", json={"plan_id": 1})

    second = client.post(f"/clients/{client_id}/memberships", json={"plan_id": 2})

    assert first.status_code == 201
    assert second.status_code == 409


def test_invalid_client_data_returns_validation_error(client: TestClient):
    blank_name = client.post("/clients", json={"name": "   ", "phone": "+79991234567"})
    invalid_phone = client.post("/clients", json={"name": "Алексей", "phone": "not-a-phone"})

    assert blank_name.status_code == 422
    assert invalid_phone.status_code == 422


def test_client_view_and_visit_history(client: TestClient):
    client_id = register(client)
    client.post(f"/clients/{client_id}/memberships", json={"plan_id": 2})
    client.post(f"/clients/{client_id}/visits")
    client.post(f"/clients/{client_id}/visits")

    client_response = client.get(f"/clients/{client_id}")
    history = client.get(f"/clients/{client_id}/visits")

    assert client_response.status_code == 200
    assert "id" not in client_response.json()["active_membership"]
    assert "plan" not in client_response.json()["active_membership"]
    assert client_response.json()["active_membership"]["plan_name"] == "8 занятий"
    assert client_response.json()["active_membership"]["plan_id"] == 2
    assert client_response.json()["active_membership"]["remaining_visits"] == 6
    assert history.status_code == 200
    assert len(history.json()) == 2
    assert history.json()[0]["id"] > history.json()[1]["id"]


def test_plans_are_created_at_startup(client: TestClient):
    response = client.get("/plans")

    assert response.status_code == 200
    assert [plan["id"] for plan in response.json()] == [1, 2, 3]


def test_client_routes_use_id_path_parameter(client: TestClient):
    paths = client.get("/openapi.json").json()["paths"]

    assert "/clients/{id}" in paths
    assert "/clients/{id}/memberships" in paths
    assert "/clients/{id}/visits" in paths
    assert "/clients/{client_id}" not in paths


def test_membership_is_inactive_after_expiration_date():
    purchase_date = date(2026, 1, 1)
    membership = Membership(
        plan=Plan(duration_days=7),
        purchased_at=datetime(2026, 1, 1),
        remaining_visits=1,
    )

    assert membership_is_active(membership, purchase_date + timedelta(days=7))
    assert not membership_is_active(membership, purchase_date + timedelta(days=8))
