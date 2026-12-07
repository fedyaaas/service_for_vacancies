import pytest


def payload(id_of_departments, **changes):
    body = {
        "title": "Аналитик данных",
        "description": "Анализ данных внутренних сервисов",
        "department_id": id_of_departments,
    }
    return {**body, **changes}


async def test_create_by_hr(client, hr, department, skills):
    body = payload(department["id"], skill_ids=[s["id"] for s in skills])
    resp = await client.post("/vacancies/", json=body, headers=hr.headers)
    assert resp.status_code == 201
    created = resp.json()
    assert created["status"] == "draft"
    assert created["created_by_id"] == hr.id
    assert created["department_id"] == department["id"]
    assert {skill["name"] for skill in created["skills"]} == {"Python", "SQL"}


async def test_create_by_admin(client, admin, department):
    resp = await client.post(
        "/vacancies/", json=payload(department["id"]), headers=admin.headers
    )
    assert resp.status_code == 201


async def test_create_forbidden_for_employee(client, employee, department):
    resp = await client.post(
        "/vacancies/", json=payload(department["id"]), headers=employee.headers
    )
    assert resp.status_code == 403


async def test_create_without_token(client, department):
    resp = await client.post("/vacancies/", json=payload(department["id"]))
    assert resp.status_code == 401


async def test_create_unknown_department(client, hr):
    resp = await client.post("/vacancies/", json=payload(999), headers=hr.headers)
    assert resp.status_code == 404


async def test_create_unknown_skill(client, hr, department):
    body = payload(department["id"], skill_ids=[999])
    resp = await client.post("/vacancies/", json=body, headers=hr.headers)
    assert resp.status_code == 404


async def test_create_duplicate_skill_ids(client, hr, department, skills):
    body = payload(department["id"], skill_ids=[skills[0]["id"]] * 2)
    resp = await client.post("/vacancies/", json=body, headers=hr.headers)
    assert resp.status_code == 201
    assert len(resp.json()["skills"]) == 1


@pytest.mark.parametrize(
    "changes",
    [
        {"title": "AB"},
        {"title": "A" * 201},
        {"description": "коротко"},
        {"department_id": "abc"},
        {"skill_ids": "python"},
    ],
)
async def test_create_invalid_data(client, hr, department, changes):
    body = {**payload(department["id"]), **changes}
    resp = await client.post("/vacancies/", json=body, headers=hr.headers)
    assert resp.status_code == 422


async def test_create_missing_department(client, hr):
    body = {"title": "Аналитик", "description": "Анализ данных сервисов"}
    resp = await client.post("/vacancies/", json=body, headers=hr.headers)
    assert resp.status_code == 422


async def test_create_boundary_lengths(client, hr, department):
    body = payload(department["id"], title="A" * 200, description="x" * 10)
    resp = await client.post("/vacancies/", json=body, headers=hr.headers)
    assert resp.status_code == 201
    body = payload(department["id"], title="ABC")
    resp = await client.post("/vacancies/", json=body, headers=hr.headers)
    assert resp.status_code == 201


async def test_sql_injection_in_title_is_stored_as_text(client, hr, department):
    title = "x'); DROP TABLE vacancies; --"
    resp = await client.post(
        "/vacancies/", json=payload(department["id"], title=title), headers=hr.headers
    )
    assert resp.status_code == 201
    assert resp.json()["title"] == title
    resp = await client.get("/vacancies/", headers=hr.headers)
    assert resp.status_code == 200
    assert len(resp.json()) == 1


async def test_list_employee_sees_only_open(client, employee, make_vacancy):
    await make_vacancy("draft")
    await make_vacancy("closed")
    opened = await make_vacancy("open")
    resp = await client.get("/vacancies/", headers=employee.headers)
    assert resp.status_code == 200
    assert [v["id"] for v in resp.json()] == [opened["id"]]


async def test_list_employee_cannot_request_drafts(client, employee, make_vacancy):
    await make_vacancy("draft")
    resp = await client.get(
        "/vacancies/", params={"vacancy_status": "draft"}, headers=employee.headers
    )
    assert resp.json() == []


async def test_list_hr_sees_all(client, hr, make_vacancy):
    for status in ("draft", "open", "closed"):
        await make_vacancy(status)
    resp = await client.get("/vacancies/", headers=hr.headers)
    assert len(resp.json()) == 3


@pytest.mark.parametrize("status", ["draft", "open", "closed"])
async def test_list_filter_by_status(client, hr, make_vacancy, status):
    for name in ("draft", "open", "closed"):
        await make_vacancy(name)
    resp = await client.get(
        "/vacancies/", params={"vacancy_status": status}, headers=hr.headers
    )
    assert [v["status"] for v in resp.json()] == [status]


async def test_list_filter_by_department(client, admin, hr, make_vacancy):
    other = await client.post(
        "/departments/", json={"name": "Другой отдел"}, headers=admin.headers
    )
    await make_vacancy()
    in_other = await make_vacancy(id_of_departments=other.json()["id"])
    resp = await client.get(
        "/vacancies/",
        params={"id_of_departments": other.json()["id"]},
        headers=hr.headers,
    )
    assert [v["id"] for v in resp.json()] == [in_other["id"]]


async def test_list_invalid_status_filter(client, hr):
    resp = await client.get(
        "/vacancies/", params={"vacancy_status": "archived"}, headers=hr.headers
    )
    assert resp.status_code == 422


async def test_list_without_token(client):
    resp = await client.get("/vacancies/")
    assert resp.status_code == 401


async def test_read_open_by_employee(client, employee, open_vacancy):
    resp = await client.get(
        f"/vacancies/{open_vacancy['id']}", headers=employee.headers
    )
    assert resp.status_code == 200
    assert resp.json()["id"] == open_vacancy["id"]


async def test_read_draft_hidden_from_employee(client, employee, make_vacancy):
    vacancy = await make_vacancy("draft")
    resp = await client.get(f"/vacancies/{vacancy['id']}", headers=employee.headers)
    assert resp.status_code == 404


async def test_read_draft_by_hr(client, hr, make_vacancy):
    vacancy = await make_vacancy("draft")
    resp = await client.get(f"/vacancies/{vacancy['id']}", headers=hr.headers)
    assert resp.status_code == 200


async def test_read_unknown(client, employee):
    resp = await client.get("/vacancies/999", headers=employee.headers)
    assert resp.status_code == 404


async def test_update_partial(client, hr, make_vacancy):
    vacancy = await make_vacancy()
    resp = await client.patch(
        f"/vacancies/{vacancy['id']}",
        json={"title": "Новое название"},
        headers=hr.headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["title"] == "Новое название"
    assert body["description"] == vacancy["description"]
    assert body["status"] == "draft"


@pytest.mark.parametrize("status", ["open", "closed", "draft"])
async def test_update_status(client, hr, make_vacancy, status):
    vacancy = await make_vacancy()
    resp = await client.patch(
        f"/vacancies/{vacancy['id']}", json={"status": status}, headers=hr.headers
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == status


async def test_update_skills(client, hr, make_vacancy, skills):
    vacancy = await make_vacancy(ids_of_skills=[skills[0]["id"]])
    resp = await client.patch(
        f"/vacancies/{vacancy['id']}",
        json={"skill_ids": [skills[1]["id"]]},
        headers=hr.headers,
    )
    assert [skill["name"] for skill in resp.json()["skills"]] == ["SQL"]
    resp = await client.patch(
        f"/vacancies/{vacancy['id']}", json={"skill_ids": []}, headers=hr.headers
    )
    assert resp.json()["skills"] == []


async def test_update_unknown_vacancy(client, hr):
    resp = await client.patch(
        "/vacancies/999", json={"title": "Новое"}, headers=hr.headers
    )
    assert resp.status_code == 404


async def test_update_unknown_department(client, hr, make_vacancy):
    vacancy = await make_vacancy()
    resp = await client.patch(
        f"/vacancies/{vacancy['id']}", json={"department_id": 999}, headers=hr.headers
    )
    assert resp.status_code == 404


async def test_update_unknown_skill(client, hr, make_vacancy):
    vacancy = await make_vacancy()
    resp = await client.patch(
        f"/vacancies/{vacancy['id']}", json={"skill_ids": [999]}, headers=hr.headers
    )
    assert resp.status_code == 404


@pytest.mark.parametrize(
    "changes", [{"title": "AB"}, {"description": "коротко"}, {"status": "archived"}]
)
async def test_update_invalid_data(client, hr, make_vacancy, changes):
    vacancy = await make_vacancy()
    resp = await client.patch(
        f"/vacancies/{vacancy['id']}", json=changes, headers=hr.headers
    )
    assert resp.status_code == 422


async def test_update_forbidden_for_employee(client, employee, open_vacancy):
    resp = await client.patch(
        f"/vacancies/{open_vacancy['id']}",
        json={"title": "Взлом"},
        headers=employee.headers,
    )
    assert resp.status_code == 403


async def test_delete(client, hr, make_vacancy):
    vacancy = await make_vacancy()
    resp = await client.delete(f"/vacancies/{vacancy['id']}", headers=hr.headers)
    assert resp.status_code == 204
    resp = await client.get(f"/vacancies/{vacancy['id']}", headers=hr.headers)
    assert resp.status_code == 404


async def test_delete_unknown(client, hr):
    resp = await client.delete("/vacancies/999", headers=hr.headers)
    assert resp.status_code == 404


async def test_delete_forbidden_for_employee(client, employee, open_vacancy):
    resp = await client.delete(
        f"/vacancies/{open_vacancy['id']}", headers=employee.headers
    )
    assert resp.status_code == 403


async def test_delete_removes_applications(client, employee, open_vacancy, hr):
    await client.post(
        "/applications/",
        json={"vacancy_id": open_vacancy["id"]},
        headers=employee.headers,
    )
    await client.delete(f"/vacancies/{open_vacancy['id']}", headers=hr.headers)
    resp = await client.get("/applications/my", headers=employee.headers)
    assert resp.json() == []


async def test_unknown_skill_ids_are_listed(client, hr, department, skills):
    body = payload(department["id"], skill_ids=[skills[0]["id"], 998, 999])
    resp = await client.post("/vacancies/", json=body, headers=hr.headers)
    assert resp.status_code == 404
    assert "[998, 999]" in resp.json()["detail"]


async def test_title_spaces_are_collapsed(client, hr, department):
    body = payload(department["id"], title="  Аналитик    данных ")
    resp = await client.post("/vacancies/", json=body, headers=hr.headers)
    assert resp.status_code == 201
    assert resp.json()["title"] == "Аналитик данных"


async def test_update_with_empty_body(client, hr, make_vacancy):
    vacancy = await make_vacancy()
    resp = await client.patch(
        f"/vacancies/{vacancy['id']}", json={}, headers=hr.headers
    )
    assert resp.status_code == 422


async def test_open_vacancy_cannot_return_to_draft(client, hr, open_vacancy):
    resp = await client.patch(
        f"/vacancies/{open_vacancy['id']}", json={"status": "draft"}, headers=hr.headers
    )
    assert resp.status_code == 409


async def test_closed_vacancy_can_be_reopened(client, hr, make_vacancy):
    vacancy = await make_vacancy("closed")
    resp = await client.patch(
        f"/vacancies/{vacancy['id']}", json={"status": "open"}, headers=hr.headers
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "open"


async def test_employee_sees_closed_vacancy_after_applying(
    client, hr, employee, open_vacancy
):
    await client.post(
        "/applications/",
        json={"vacancy_id": open_vacancy["id"]},
        headers=employee.headers,
    )
    await client.patch(
        f"/vacancies/{open_vacancy['id']}",
        json={"status": "closed"},
        headers=hr.headers,
    )
    resp = await client.get(
        f"/vacancies/{open_vacancy['id']}", headers=employee.headers
    )
    assert resp.status_code == 200


async def test_closed_vacancy_hidden_without_application(
    client, employee, make_vacancy
):
    vacancy = await make_vacancy("closed")
    resp = await client.get(f"/vacancies/{vacancy['id']}", headers=employee.headers)
    assert resp.status_code == 404


async def test_update_skills_keeps_unchanged(client, hr, make_vacancy, skills):
    vacancy = await make_vacancy(ids_of_skills=[skills[0]["id"]])
    resp = await client.patch(
        f"/vacancies/{vacancy['id']}",
        json={"skill_ids": [skills[0]["id"], skills[1]["id"]]},
        headers=hr.headers,
    )
    assert resp.status_code == 200
    names = sorted(skill["name"] for skill in resp.json()["skills"])
    assert names == ["Python", "SQL"]
