import pytest

from app.core.config import settings
from app.core.security import create_access_token

NEW_USER = {
    "email": "Ivan@Example.com",
    "password": "password123",
    "full_name": "Иван Иванов",
}


async def test_register_success(client):
    resp = await client.post("/auth/register", json=NEW_USER)
    assert resp.status_code == 201
    body = resp.json()
    assert body["email"] == "ivan@example.com"
    assert body["role"] == "employee"
    assert body["department_id"] is None
    assert "password" not in body
    assert "hashed_password" not in body


async def test_register_with_department(client, department):
    resp = await client.post(
        "/auth/register", json={**NEW_USER, "department_id": department["id"]}
    )
    assert resp.status_code == 201
    assert resp.json()["department_id"] == department["id"]


async def test_register_unknown_department(client):
    resp = await client.post("/auth/register", json={**NEW_USER, "department_id": 999})
    assert resp.status_code == 404


async def test_register_duplicate_email_ignores_case(client):
    await client.post("/auth/register", json=NEW_USER)
    resp = await client.post(
        "/auth/register", json={**NEW_USER, "email": "IVAN@example.com"}
    )
    assert resp.status_code == 409


async def test_register_cannot_choose_role(client):
    resp = await client.post("/auth/register", json={**NEW_USER, "role": "admin"})
    assert resp.status_code == 201
    assert resp.json()["role"] == "employee"


@pytest.mark.parametrize(
    "changes",
    [
        {"email": "not-an-email"},
        {"password": "short12"},
        {"password": "x" * 129},
        {"full_name": "A"},
        {"full_name": "A" * 201},
    ],
)
async def test_register_invalid_data(client, changes):
    resp = await client.post("/auth/register", json={**NEW_USER, **changes})
    assert resp.status_code == 422


async def test_register_missing_fields(client):
    resp = await client.post("/auth/register", json={})
    assert resp.status_code == 422


async def test_register_boundary_password(client):
    resp = await client.post(
        "/auth/register", json={**NEW_USER, "password": "abcdef12"}
    )
    assert resp.status_code == 201


async def test_login_success(client):
    await client.post("/auth/register", json=NEW_USER)
    resp = await client.post(
        "/auth/login", data={"username": "ivan@example.com", "password": "password123"}
    )
    assert resp.status_code == 200
    assert resp.json()["token_type"] == "bearer"
    assert resp.json()["access_token"]


async def test_login_ignores_email_case(client):
    await client.post("/auth/register", json=NEW_USER)
    resp = await client.post(
        "/auth/login", data={"username": "IVAN@example.com", "password": "password123"}
    )
    assert resp.status_code == 200


async def test_login_wrong_password(client):
    await client.post("/auth/register", json=NEW_USER)
    resp = await client.post(
        "/auth/login", data={"username": "ivan@example.com", "password": "wrong-pass"}
    )
    assert resp.status_code == 401
    assert resp.headers["www-authenticate"] == "Bearer"


async def test_login_unknown_user(client):
    resp = await client.post(
        "/auth/login",
        data={"username": "nobody@example.com", "password": "password123"},
    )
    assert resp.status_code == 401


async def test_login_missing_fields(client):
    resp = await client.post("/auth/login", data={})
    assert resp.status_code == 422


async def test_me(client, employee):
    resp = await client.get("/auth/me", headers=employee.headers)
    assert resp.status_code == 200
    assert resp.json()["id"] == employee.id
    assert resp.json()["email"] == employee.email


async def test_me_without_token(client):
    resp = await client.get("/auth/me")
    assert resp.status_code == 401


async def test_me_with_garbage_token(client):
    resp = await client.get("/auth/me", headers={"Authorization": "Bearer garbage"})
    assert resp.status_code == 401


async def test_me_token_of_deleted_user(client):
    token = create_access_token(99999)
    resp = await client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 401


@pytest.mark.parametrize("password", ["12345678", "abcdefgh", "abc 12345"])
async def test_register_weak_password(client, password):
    resp = await client.post("/auth/register", json={**NEW_USER, "password": password})
    assert resp.status_code == 422


async def test_register_normalizes_full_name(client):
    resp = await client.post(
        "/auth/register",
        json={**NEW_USER, "full_name": "  иван   петров-водкин "},
    )
    assert resp.status_code == 201
    assert resp.json()["full_name"] == "Иван Петров-Водкин"


@pytest.mark.parametrize("full_name", ["Иван2 Иванов", "   ", "Иван_Иванов"])
async def test_register_invalid_full_name(client, full_name):
    resp = await client.post(
        "/auth/register", json={**NEW_USER, "full_name": full_name}
    )
    assert resp.status_code == 422


async def test_login_blocked_after_too_many_failures(client):
    await client.post("/auth/register", json=NEW_USER)
    wrong = {"username": "ivan@example.com", "password": "wrong-pass"}
    for _ in range(settings.login_max_attempts):
        resp = await client.post("/auth/login", data=wrong)
        assert resp.status_code == 401
    right = {"username": "IVAN@example.com", "password": "password123"}
    resp = await client.post("/auth/login", data=right)
    assert resp.status_code == 429
    assert int(resp.headers["retry-after"]) >= 1


async def test_successful_login_resets_failures(client):
    await client.post("/auth/register", json=NEW_USER)
    wrong = {"username": "ivan@example.com", "password": "wrong-pass"}
    right = {"username": "ivan@example.com", "password": "password123"}
    for _ in range(settings.login_max_attempts - 1):
        await client.post("/auth/login", data=wrong)
    assert (await client.post("/auth/login", data=right)).status_code == 200
    for _ in range(settings.login_max_attempts - 1):
        await client.post("/auth/login", data=wrong)
    assert (await client.post("/auth/login", data=right)).status_code == 200


async def test_limit_is_per_email(client):
    await client.post("/auth/register", json=NEW_USER)
    other = {"username": "nobody@example.com", "password": "wrong-pass"}
    for _ in range(settings.login_max_attempts):
        await client.post("/auth/login", data=other)
    right = {"username": "ivan@example.com", "password": "password123"}
    assert (await client.post("/auth/login", data=right)).status_code == 200
