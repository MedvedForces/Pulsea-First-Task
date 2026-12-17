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


def test_duplicate_phone_returns_conflict(client: TestClient): # повторная рега 409
    register(client)

    response = client.post("/clients", json={"name": "Другой", "phone": "+79991234567"})

    assert response.status_code == 409


def test_visit_consumes_last_session_then_is_rejected(client: TestClient): # проверка лимита у абонемента
    client_id = register(client)
    bought = client.post(f"/clients/{client_id}/memberships", json={"plan_id": 1})
    assert bought.status_code == 201

    visit = client.post(f"/clients/{client_id}/visits")
    rejected = client.post(f"/clients/{client_id}/visits")

    assert visit.status_code == 201
    assert visit.json()["remaining_visits"] == 0
    assert rejected.status_code == 400
    assert rejected.json()["detail"] == "Нет активного абонемента"


def test_unlimited_membership_does_not_consume_sessions(client: TestClient): # у безлимита занятия не списываются
    client_id = register(client)
    bought = client.post(f"/clients/{client_id}/memberships", json={"plan_id": 3})

    first = client.post(f"/clients/{client_id}/visits")
    second = client.post(f"/clients/{client_id}/visits")

    assert bought.status_code == 201
    assert bought.json()["remaining_visits"] is None
    assert first.status_code == second.status_code == 201
    assert first.json()["remaining_visits"] is None # кол во занятий None = inf, то есть при списывании должно корректно остаться None
    assert second.json()["remaining_visits"] is None


def test_cannot_buy_second_active_membership(client: TestClient): # второй абонемент купить нельзя
    client_id = register(client)
    first = client.post(f"/clients/{client_id}/memberships", json={"plan_id": 1})

    second = client.post(f"/clients/{client_id}/memberships", json={"plan_id": 2})

    assert first.status_code == 201
    assert second.status_code == 409


def test_invalid_client_data_returns_validation_error(client: TestClient): # не валидное имя и телефон
    blank_name = client.post("/clients", json={"name": "   ", "phone": "+79991234567"})
    invalid_phone = client.post("/clients", json={"name": "Алексей", "phone": "not-a-phone"})

    assert blank_name.status_code == 422
    assert invalid_phone.status_code == 422


def test_plans_are_created_at_startup(client: TestClient): #корректно возвращаются абонементы в response
    response = client.get("/plans")

    assert response.status_code == 200
    assert [plan["id"] for plan in response.json()] == [1, 2, 3]


def test_find_client_by_phone(client: TestClient):
    client_id = register(client)
    client.post(f"/clients/{client_id}/memberships", json={"plan_id": 1})

    response = client.get("/clients", params={"phone": "+79991234567"})
    missing = client.get("/clients", params={"phone": "+79991234568"})
    invalid = client.get("/clients", params={"phone": "not-a-phone"})

    assert response.status_code == 200
    assert response.json()["id"] == client_id
    assert response.json()["active_membership"]["plan_name"] == "Разовое"
    assert missing.status_code == 404
    assert invalid.status_code == 422


def test_phone_query_has_no_format_constraints_in_openapi(client: TestClient):
    parameter = client.get("/openapi.json").json()["paths"]["/clients"]["get"]["parameters"][0]

    assert parameter["name"] == "phone"
    assert parameter["in"] == "query"
    assert not {"minLength", "maxLength", "pattern"} & parameter["schema"].keys()


def test_membership_is_inactive_after_expiration_date(): # Проверка дэдлайна абонемента
    purchase_date = date(2026, 1, 1)
    membership = Membership(
        plan=Plan(duration_days=7),
        purchased_at=datetime(2026, 1, 1),
        remaining_visits=1,
    )

    assert membership_is_active(membership, purchase_date + timedelta(days=7))
    assert not membership_is_active(membership, purchase_date + timedelta(days=8))
