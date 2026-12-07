import pytest


async def apply(client, account, id_of_vacancies, **extra):
    return await client.post(
        "/applications/",
        json={"vacancy_id": id_of_vacancies, **extra},
        headers=account.headers,
    )


async def test_apply_success(client, employee, open_vacancy):
    resp = await apply(
        client, employee, open_vacancy["id"], cover_letter="Хочу в команду"
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["status"] == "submitted"
    assert body["user_id"] == employee.id
    assert body["vacancy_id"] == open_vacancy["id"]
    assert body["cover_letter"] == "Хочу в команду"


async def test_apply_without_cover_letter(client, employee, open_vacancy):
    resp = await apply(client, employee, open_vacancy["id"])
    assert resp.status_code == 201
    assert resp.json()["cover_letter"] is None


async def test_apply_without_token(client, open_vacancy):
    resp = await client.post("/applications/", json={"vacancy_id": open_vacancy["id"]})
    assert resp.status_code == 401


async def test_apply_unknown_vacancy(client, employee):
    resp = await apply(client, employee, 999)
    assert resp.status_code == 404


@pytest.mark.parametrize("status", ["draft", "closed"])
async def test_apply_to_not_open_vacancy(client, employee, make_vacancy, status):
    vacancy = await make_vacancy(status)
    resp = await apply(client, employee, vacancy["id"])
    assert resp.status_code == 400


async def test_apply_twice(client, employee, open_vacancy):
    await apply(client, employee, open_vacancy["id"])
    resp = await apply(client, employee, open_vacancy["id"])
    assert resp.status_code == 409


async def test_different_users_can_apply_to_same_vacancy(
    client, make_account, open_vacancy
):
    first = await make_account()
    second = await make_account()
    assert (await apply(client, first, open_vacancy["id"])).status_code == 201
    assert (await apply(client, second, open_vacancy["id"])).status_code == 201


async def test_same_user_can_apply_to_different_vacancies(
    client, employee, make_vacancy
):
    first = await make_vacancy("open")
    second = await make_vacancy("open", title="Другая вакансия")
    assert (await apply(client, employee, first["id"])).status_code == 201
    assert (await apply(client, employee, second["id"])).status_code == 201


@pytest.mark.parametrize("length, code", [(2000, 201), (2001, 422)])
async def test_cover_letter_limit(client, employee, open_vacancy, length, code):
    resp = await apply(client, employee, open_vacancy["id"], cover_letter="x" * length)
    assert resp.status_code == code


@pytest.mark.parametrize("body", [{}, {"vacancy_id": "abc"}, {"cover_letter": "текст"}])
async def test_apply_invalid_data(client, employee, body):
    resp = await client.post("/applications/", json=body, headers=employee.headers)
    assert resp.status_code == 422


async def test_my_applications_only_own(client, make_account, open_vacancy):
    first = await make_account()
    second = await make_account()
    await apply(client, first, open_vacancy["id"])
    resp = await client.get("/applications/my", headers=first.headers)
    assert [a["user_id"] for a in resp.json()] == [first.id]
    resp = await client.get("/applications/my", headers=second.headers)
    assert resp.json() == []


async def test_my_applications_without_token(client):
    resp = await client.get("/applications/my")
    assert resp.status_code == 401


async def test_list_for_hr_with_filter(client, hr, make_account, make_vacancy):
    first_vacancy = await make_vacancy("open")
    second_vacancy = await make_vacancy("open", title="Другая вакансия")
    user = await make_account()
    await apply(client, user, first_vacancy["id"])
    await apply(client, user, second_vacancy["id"])
    resp = await client.get("/applications/", headers=hr.headers)
    assert len(resp.json()) == 2
    resp = await client.get(
        "/applications/",
        params={"id_of_vacancies": second_vacancy["id"]},
        headers=hr.headers,
    )
    assert [a["vacancy_id"] for a in resp.json()] == [second_vacancy["id"]]


async def test_list_forbidden_for_employee(client, employee):
    resp = await client.get("/applications/", headers=employee.headers)
    assert resp.status_code == 403


async def test_list_without_token(client):
    resp = await client.get("/applications/")
    assert resp.status_code == 401


@pytest.mark.parametrize("status", ["in_review", "accepted", "rejected"])
async def test_change_status(client, hr, employee, open_vacancy, status):
    application = (await apply(client, employee, open_vacancy["id"])).json()
    resp = await client.patch(
        f"/applications/{application['id']}/status",
        json={"status": status},
        headers=hr.headers,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == status


async def test_change_status_chain(client, hr, employee, open_vacancy):
    application = (await apply(client, employee, open_vacancy["id"])).json()
    url = f"/applications/{application['id']}/status"
    resp = await client.patch(url, json={"status": "in_review"}, headers=hr.headers)
    assert resp.status_code == 200
    resp = await client.patch(url, json={"status": "accepted"}, headers=hr.headers)
    assert resp.status_code == 200
    resp = await client.get("/applications/my", headers=employee.headers)
    assert resp.json()[0]["status"] == "accepted"


@pytest.mark.parametrize("final", ["accepted", "rejected"])
async def test_final_status_cannot_change(client, hr, employee, open_vacancy, final):
    application = (await apply(client, employee, open_vacancy["id"])).json()
    url = f"/applications/{application['id']}/status"
    await client.patch(url, json={"status": final}, headers=hr.headers)
    resp = await client.patch(url, json={"status": "in_review"}, headers=hr.headers)
    assert resp.status_code == 409


async def test_cannot_return_to_submitted(client, hr, employee, open_vacancy):
    application = (await apply(client, employee, open_vacancy["id"])).json()
    url = f"/applications/{application['id']}/status"
    await client.patch(url, json={"status": "in_review"}, headers=hr.headers)
    resp = await client.patch(url, json={"status": "submitted"}, headers=hr.headers)
    assert resp.status_code == 400


async def test_change_status_forbidden_for_employee(client, employee, open_vacancy):
    application = (await apply(client, employee, open_vacancy["id"])).json()
    resp = await client.patch(
        f"/applications/{application['id']}/status",
        json={"status": "accepted"},
        headers=employee.headers,
    )
    assert resp.status_code == 403


async def test_change_status_unknown_application(client, hr):
    resp = await client.patch(
        "/applications/999/status", json={"status": "accepted"}, headers=hr.headers
    )
    assert resp.status_code == 404


async def test_change_status_invalid_value(client, hr, employee, open_vacancy):
    application = (await apply(client, employee, open_vacancy["id"])).json()
    resp = await client.patch(
        f"/applications/{application['id']}/status",
        json={"status": "hired"},
        headers=hr.headers,
    )
    assert resp.status_code == 422


async def test_withdraw_and_apply_again(client, employee, open_vacancy):
    application = (await apply(client, employee, open_vacancy["id"])).json()
    resp = await client.delete(
        f"/applications/{application['id']}", headers=employee.headers
    )
    assert resp.status_code == 204
    resp = await client.get("/applications/my", headers=employee.headers)
    assert resp.json() == []
    assert (await apply(client, employee, open_vacancy["id"])).status_code == 201


async def test_withdraw_someone_elses_application(client, make_account, open_vacancy):
    owner = await make_account()
    stranger = await make_account()
    application = (await apply(client, owner, open_vacancy["id"])).json()
    resp = await client.delete(
        f"/applications/{application['id']}", headers=stranger.headers
    )
    assert resp.status_code == 404


async def test_withdraw_after_review_started(client, hr, employee, open_vacancy):
    application = (await apply(client, employee, open_vacancy["id"])).json()
    await client.patch(
        f"/applications/{application['id']}/status",
        json={"status": "in_review"},
        headers=hr.headers,
    )
    resp = await client.delete(
        f"/applications/{application['id']}", headers=employee.headers
    )
    assert resp.status_code == 409


async def test_withdraw_unknown(client, employee):
    resp = await client.delete("/applications/999", headers=employee.headers)
    assert resp.status_code == 404


async def test_withdraw_without_token(client):
    resp = await client.delete("/applications/1")
    assert resp.status_code == 401


async def test_cover_letter_is_cleaned(client, employee, open_vacancy):
    resp = await apply(
        client,
        employee,
        open_vacancy["id"],
        cover_letter="  Добрый день  \n\n\n\n  Готов к работе  \n  ",
    )
    assert resp.status_code == 201
    assert resp.json()["cover_letter"] == "Добрый день\n\nГотов к работе"


async def test_blank_cover_letter_becomes_none(client, employee, open_vacancy):
    resp = await apply(client, employee, open_vacancy["id"], cover_letter=" \n  ")
    assert resp.status_code == 201
    assert resp.json()["cover_letter"] is None


async def test_cannot_set_same_status_twice(client, hr, employee, open_vacancy):
    application = (await apply(client, employee, open_vacancy["id"])).json()
    url = f"/applications/{application['id']}/status"
    await client.patch(url, json={"status": "in_review"}, headers=hr.headers)
    resp = await client.patch(url, json={"status": "in_review"}, headers=hr.headers)
    assert resp.status_code == 409
