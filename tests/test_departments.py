import pytest


async def test_list_is_public_and_empty(client):
    resp = await client.get("/departments/")
    assert resp.status_code == 200
    assert resp.json() == []


async def test_create_and_read(client, admin):
    resp = await client.post(
        "/departments/", json={"name": "Разработка"}, headers=admin.headers
    )
    assert resp.status_code == 201
    created = resp.json()
    assert created["name"] == "Разработка"
    resp = await client.get(f"/departments/{created['id']}")
    assert resp.status_code == 200
    assert resp.json() == created
    resp = await client.get("/departments/")
    assert resp.json() == [created]


async def test_create_forbidden_for_employee_and_hr(client, employee, hr):
    for account in (employee, hr):
        resp = await client.post(
            "/departments/", json={"name": "Отдел"}, headers=account.headers
        )
        assert resp.status_code == 403


async def test_create_without_token(client):
    resp = await client.post("/departments/", json={"name": "Отдел"})
    assert resp.status_code == 401


async def test_create_duplicate(client, admin, department):
    resp = await client.post(
        "/departments/", json={"name": department["name"]}, headers=admin.headers
    )
    assert resp.status_code == 409


@pytest.mark.parametrize("name", ["A", "", "A" * 101])
async def test_create_invalid_name(client, admin, name):
    resp = await client.post(
        "/departments/", json={"name": name}, headers=admin.headers
    )
    assert resp.status_code == 422


@pytest.mark.parametrize("name", ["AB", "A" * 100])
async def test_create_boundary_name(client, admin, name):
    resp = await client.post(
        "/departments/", json={"name": name}, headers=admin.headers
    )
    assert resp.status_code == 201


async def test_read_unknown(client):
    resp = await client.get("/departments/999")
    assert resp.status_code == 404


async def test_read_invalid_id(client):
    resp = await client.get("/departments/abc")
    assert resp.status_code == 422


async def test_update(client, admin, department):
    resp = await client.put(
        f"/departments/{department['id']}",
        json={"name": "Новое название"},
        headers=admin.headers,
    )
    assert resp.status_code == 200
    assert resp.json()["name"] == "Новое название"


async def test_update_same_name_is_allowed(client, admin, department):
    resp = await client.put(
        f"/departments/{department['id']}",
        json={"name": department["name"]},
        headers=admin.headers,
    )
    assert resp.status_code == 200


async def test_update_to_existing_name(client, admin, department):
    other = await client.post(
        "/departments/", json={"name": "Другой отдел"}, headers=admin.headers
    )
    resp = await client.put(
        f"/departments/{other.json()['id']}",
        json={"name": department["name"]},
        headers=admin.headers,
    )
    assert resp.status_code == 409


async def test_update_unknown(client, admin):
    resp = await client.put(
        "/departments/999", json={"name": "Отдел"}, headers=admin.headers
    )
    assert resp.status_code == 404


async def test_update_forbidden_for_employee(client, employee, department):
    resp = await client.put(
        f"/departments/{department['id']}",
        json={"name": "Взлом"},
        headers=employee.headers,
    )
    assert resp.status_code == 403


async def test_delete(client, admin, department):
    resp = await client.delete(
        f"/departments/{department['id']}", headers=admin.headers
    )
    assert resp.status_code == 204
    resp = await client.get(f"/departments/{department['id']}")
    assert resp.status_code == 404


async def test_delete_unknown(client, admin):
    resp = await client.delete("/departments/999", headers=admin.headers)
    assert resp.status_code == 404


async def test_delete_forbidden_for_employee(client, employee, department):
    resp = await client.delete(
        f"/departments/{department['id']}", headers=employee.headers
    )
    assert resp.status_code == 403


async def test_delete_department_with_vacancy(client, admin, department, make_vacancy):
    await make_vacancy()
    resp = await client.delete(
        f"/departments/{department['id']}", headers=admin.headers
    )
    assert resp.status_code == 409
    resp = await client.get(f"/departments/{department['id']}")
    assert resp.status_code == 200


async def test_delete_department_with_employee(client, admin, department):
    await client.post(
        "/auth/register",
        json={
            "email": "dep@example.com",
            "password": "password123",
            "full_name": "Сотрудник Отдела",
            "department_id": department["id"],
        },
    )
    resp = await client.delete(
        f"/departments/{department['id']}", headers=admin.headers
    )
    assert resp.status_code == 409


async def test_create_duplicate_in_other_case(client, admin):
    first = await client.post(
        "/departments/", json={"name": "Marketing"}, headers=admin.headers
    )
    assert first.status_code == 201
    resp = await client.post(
        "/departments/", json={"name": "MARKETING"}, headers=admin.headers
    )
    assert resp.status_code == 409
