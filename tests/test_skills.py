import pytest


async def test_list_is_public(client, skills):
    resp = await client.get("/skills/")
    assert resp.status_code == 200
    assert [skill["name"] for skill in resp.json()] == ["Python", "SQL"]


async def test_create_and_read(client, admin):
    resp = await client.post("/skills/", json={"name": "Docker"}, headers=admin.headers)
    assert resp.status_code == 201
    created = resp.json()
    resp = await client.get(f"/skills/{created['id']}")
    assert resp.status_code == 200
    assert resp.json() == created


async def test_create_forbidden_for_employee_and_hr(client, employee, hr):
    for account in (employee, hr):
        resp = await client.post(
            "/skills/", json={"name": "Docker"}, headers=account.headers
        )
        assert resp.status_code == 403


async def test_create_without_token(client):
    resp = await client.post("/skills/", json={"name": "Docker"})
    assert resp.status_code == 401


async def test_create_duplicate(client, admin, skills):
    resp = await client.post("/skills/", json={"name": "Python"}, headers=admin.headers)
    assert resp.status_code == 409


@pytest.mark.parametrize("name", ["", "A" * 101])
async def test_create_invalid_name(client, admin, name):
    resp = await client.post("/skills/", json={"name": name}, headers=admin.headers)
    assert resp.status_code == 422


@pytest.mark.parametrize("name", ["A", "A" * 100])
async def test_create_boundary_name(client, admin, name):
    resp = await client.post("/skills/", json={"name": name}, headers=admin.headers)
    assert resp.status_code == 201


async def test_read_unknown(client):
    resp = await client.get("/skills/999")
    assert resp.status_code == 404


async def test_update(client, admin, skills):
    resp = await client.put(
        f"/skills/{skills[0]['id']}", json={"name": "Python 3"}, headers=admin.headers
    )
    assert resp.status_code == 200
    assert resp.json()["name"] == "Python 3"


async def test_update_same_name_is_allowed(client, admin, skills):
    resp = await client.put(
        f"/skills/{skills[0]['id']}", json={"name": "Python"}, headers=admin.headers
    )
    assert resp.status_code == 200


async def test_update_to_existing_name(client, admin, skills):
    resp = await client.put(
        f"/skills/{skills[0]['id']}", json={"name": "SQL"}, headers=admin.headers
    )
    assert resp.status_code == 409


async def test_update_unknown(client, admin):
    resp = await client.put("/skills/999", json={"name": "Go"}, headers=admin.headers)
    assert resp.status_code == 404


async def test_update_forbidden_for_employee(client, employee, skills):
    resp = await client.put(
        f"/skills/{skills[0]['id']}", json={"name": "Взлом"}, headers=employee.headers
    )
    assert resp.status_code == 403


async def test_delete(client, admin, skills):
    resp = await client.delete(f"/skills/{skills[0]['id']}", headers=admin.headers)
    assert resp.status_code == 204
    resp = await client.get(f"/skills/{skills[0]['id']}")
    assert resp.status_code == 404


async def test_delete_unknown(client, admin):
    resp = await client.delete("/skills/999", headers=admin.headers)
    assert resp.status_code == 404


async def test_delete_forbidden_for_employee(client, employee, skills):
    resp = await client.delete(f"/skills/{skills[0]['id']}", headers=employee.headers)
    assert resp.status_code == 403


async def test_delete_skill_removes_it_from_vacancy(
    client, admin, hr, skills, make_vacancy
):
    vacancy = await make_vacancy(ids_of_skills=[s["id"] for s in skills])
    await client.delete(f"/skills/{skills[0]['id']}", headers=admin.headers)
    resp = await client.get(f"/vacancies/{vacancy['id']}", headers=hr.headers)
    assert [skill["name"] for skill in resp.json()["skills"]] == ["SQL"]


async def test_create_duplicate_in_other_case(client, admin, skills):
    resp = await client.post("/skills/", json={"name": "python"}, headers=admin.headers)
    assert resp.status_code == 409


async def test_name_spaces_are_collapsed(client, admin):
    resp = await client.post(
        "/skills/", json={"name": "  Machine    learning "}, headers=admin.headers
    )
    assert resp.status_code == 201
    assert resp.json()["name"] == "Machine learning"


async def test_name_of_only_spaces(client, admin):
    resp = await client.post("/skills/", json={"name": "   "}, headers=admin.headers)
    assert resp.status_code == 422
