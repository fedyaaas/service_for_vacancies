"""Тесты статистики для HR"""


async def test_stats_on_empty_service(client, hr):
    resp = await client.get("/stats/", headers=hr.headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["users_total"] == 1
    assert body["vacancies_by_status"] == {"draft": 0, "open": 0, "closed": 0}
    assert body["applications_by_status"] == {
        "submitted": 0,
        "in_review": 0,
        "accepted": 0,
        "rejected": 0,
    }
    assert body["top_vacancies"] == []


async def test_stats_with_data(client, hr, admin, make_account, make_vacancy):
    popular = await make_vacancy("open", title="Популярная")
    quiet = await make_vacancy("open", title="Тихая")
    await make_vacancy("draft", title="Черновик")
    await make_vacancy("closed", title="Закрытая")
    applicants = [await make_account() for _ in range(3)]
    first_application = None
    for user in applicants:
        resp = await client.post(
            "/applications/", json={"vacancy_id": popular["id"]}, headers=user.headers
        )
        first_application = first_application or resp.json()
    await client.post(
        "/applications/",
        json={"vacancy_id": quiet["id"]},
        headers=applicants[0].headers,
    )
    await client.patch(
        f"/applications/{first_application['id']}/status",
        json={"status": "accepted"},
        headers=hr.headers,
    )
    resp = await client.get("/stats/", headers=admin.headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["users_total"] == 5
    assert body["vacancies_by_status"] == {"draft": 1, "open": 2, "closed": 1}
    assert body["applications_by_status"] == {
        "submitted": 3,
        "in_review": 0,
        "accepted": 1,
        "rejected": 0,
    }
    assert body["top_vacancies"] == [
        {"vacancy_id": popular["id"], "title": "Популярная", "applications_count": 3},
        {"vacancy_id": quiet["id"], "title": "Тихая", "applications_count": 1},
    ]


async def test_stats_forbidden_for_employee(client, employee):
    resp = await client.get("/stats/", headers=employee.headers)
    assert resp.status_code == 403


async def test_stats_without_token(client):
    resp = await client.get("/stats/")
    assert resp.status_code == 401
