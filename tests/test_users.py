import pytest

from app.models import UserRole


async def test_list_users_admin(client, admin, employee):
    resp = await client.get("/users/", headers=admin.headers)
    assert resp.status_code == 200
    emails = {user["email"] for user in resp.json()}
    assert {admin.email, employee.email} <= emails


async def test_list_users_forbidden_for_employee_and_hr(client, employee, hr):
    for account in (employee, hr):
        resp = await client.get("/users/", headers=account.headers)
        assert resp.status_code == 403


async def test_list_users_without_token(client):
    resp = await client.get("/users/")
    assert resp.status_code == 401


@pytest.mark.parametrize("role", ["hr", "admin", "employee"])
async def test_change_role(client, admin, employee, role):
    resp = await client.patch(
        f"/users/{employee.id}/role", json={"role": role}, headers=admin.headers
    )
    assert resp.status_code == 200
    assert resp.json()["role"] == role


async def test_change_role_gives_new_permissions(client, admin, employee, department):
    body = {
        "title": "Аналитик",
        "description": "Анализ данных компании",
        "department_id": department["id"],
    }
    before = await client.post("/vacancies/", json=body, headers=employee.headers)
    assert before.status_code == 403
    await client.patch(
        f"/users/{employee.id}/role", json={"role": "hr"}, headers=admin.headers
    )
    after = await client.post("/vacancies/", json=body, headers=employee.headers)
    assert after.status_code == 201


async def test_change_role_unknown_user(client, admin):
    resp = await client.patch(
        "/users/999/role", json={"role": "hr"}, headers=admin.headers
    )
    assert resp.status_code == 404


async def test_change_role_invalid_value(client, admin, employee):
    resp = await client.patch(
        f"/users/{employee.id}/role", json={"role": "boss"}, headers=admin.headers
    )
    assert resp.status_code == 422


async def test_change_role_forbidden_for_employee(client, employee):
    resp = await client.patch(
        f"/users/{employee.id}/role", json={"role": "admin"}, headers=employee.headers
    )
    assert resp.status_code == 403


async def test_cannot_demote_last_admin(client, admin):
    resp = await client.patch(
        f"/users/{admin.id}/role", json={"role": "employee"}, headers=admin.headers
    )
    assert resp.status_code == 409


async def test_admin_can_step_down_if_another_admin_exists(client, admin, make_account):
    await make_account(UserRole.ADMIN)
    resp = await client.patch(
        f"/users/{admin.id}/role", json={"role": "hr"}, headers=admin.headers
    )
    assert resp.status_code == 200
    assert resp.json()["role"] == "hr"
