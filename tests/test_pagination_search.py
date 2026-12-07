import pytest


async def create_vacancies(make_vacancy, titles):
    return [await make_vacancy("open", title=title) for title in titles]


async def test_default_page_returns_everything_with_total(client, hr, make_vacancy):
    await create_vacancies(make_vacancy, ["Вакансия A", "Вакансия B", "Вакансия C"])
    resp = await client.get("/vacancies/", headers=hr.headers)
    assert resp.status_code == 200
    assert len(resp.json()) == 3
    assert resp.headers["x-total-count"] == "3"


async def test_limit_and_offset(client, hr, make_vacancy):
    await create_vacancies(make_vacancy, [f"Вакансия {n}" for n in range(5)])
    first = await client.get("/vacancies/", params={"limit": 2}, headers=hr.headers)
    assert len(first.json()) == 2
    assert first.headers["x-total-count"] == "5"
    last = await client.get(
        "/vacancies/", params={"limit": 2, "offset": 4}, headers=hr.headers
    )
    assert len(last.json()) == 1
    beyond = await client.get("/vacancies/", params={"offset": 10}, headers=hr.headers)
    assert beyond.json() == []
    assert beyond.headers["x-total-count"] == "5"


async def test_pages_do_not_overlap(client, hr, make_vacancy):
    await create_vacancies(make_vacancy, [f"Вакансия {n}" for n in range(5)])
    ids = []
    for offset in (0, 2, 4):
        resp = await client.get(
            "/vacancies/", params={"limit": 2, "offset": offset}, headers=hr.headers
        )
        ids += [vacancy["id"] for vacancy in resp.json()]
    assert len(ids) == len(set(ids)) == 5


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": 101},
        {"limit": "abc"},
        {"offset": -1},
        {"sort": "random"},
        {"search": ""},
    ],
)
async def test_invalid_query_params(client, hr, params):
    resp = await client.get("/vacancies/", params=params, headers=hr.headers)
    assert resp.status_code == 422


async def test_limit_boundaries(client, hr, make_vacancy):
    await create_vacancies(make_vacancy, ["Вакансия A"])
    for limit in (1, 100):
        resp = await client.get(
            "/vacancies/", params={"limit": limit}, headers=hr.headers
        )
        assert resp.status_code == 200


async def test_sort_orders(client, hr, make_vacancy):
    created = await create_vacancies(make_vacancy, ["Бета", "Альфа", "Гамма"])
    ids = [vacancy["id"] for vacancy in created]
    newest = await client.get("/vacancies/", headers=hr.headers)
    assert [v["id"] for v in newest.json()] == ids[::-1]
    oldest = await client.get(
        "/vacancies/", params={"sort": "oldest"}, headers=hr.headers
    )
    assert [v["id"] for v in oldest.json()] == ids
    by_title = await client.get(
        "/vacancies/", params={"sort": "title"}, headers=hr.headers
    )
    assert [v["title"] for v in by_title.json()] == ["Альфа", "Бета", "Гамма"]


async def test_search_in_title_ignores_case(client, hr, make_vacancy):
    await create_vacancies(make_vacancy, ["Python developer", "Аналитик данных"])
    resp = await client.get(
        "/vacancies/", params={"search": "PYTHON"}, headers=hr.headers
    )
    assert [v["title"] for v in resp.json()] == ["Python developer"]
    assert resp.headers["x-total-count"] == "1"


async def test_search_in_description(client, hr, department, make_vacancy):
    await make_vacancy("open", title="Первая вакансия")
    body = {
        "title": "Вторая вакансия",
        "description": "Поддержка пользователей",
        "department_id": department["id"],
    }
    await client.post("/vacancies/", json=body, headers=hr.headers)
    resp = await client.get(
        "/vacancies/", params={"search": "пользователей"}, headers=hr.headers
    )
    assert [v["title"] for v in resp.json()] == ["Вторая вакансия"]


async def test_search_without_matches(client, hr, make_vacancy):
    await create_vacancies(make_vacancy, ["Аналитик данных"])
    resp = await client.get("/vacancies/", params={"search": "zzz"}, headers=hr.headers)
    assert resp.json() == []
    assert resp.headers["x-total-count"] == "0"


@pytest.mark.parametrize("pattern", ["%", "_", "a%b"])
async def test_search_treats_wildcards_as_text(client, hr, make_vacancy, pattern):
    await create_vacancies(make_vacancy, ["Аналитик данных"])
    resp = await client.get(
        "/vacancies/", params={"search": pattern}, headers=hr.headers
    )
    assert resp.json() == []


async def test_filter_by_skill(client, hr, make_vacancy, skills):
    with_skill = await make_vacancy(
        "open", title="С навыком", ids_of_skills=(skills[0]["id"],)
    )
    await make_vacancy("open", title="Без навыка")
    resp = await client.get(
        "/vacancies/", params={"id_of_skills": skills[0]["id"]}, headers=hr.headers
    )
    assert [v["id"] for v in resp.json()] == [with_skill["id"]]


async def test_filters_are_combined_with_search(client, hr, make_vacancy, skills):
    await make_vacancy("open", title="Python backend", ids_of_skills=(skills[0]["id"],))
    await make_vacancy(
        "closed", title="Python frontend", ids_of_skills=(skills[0]["id"],)
    )
    await make_vacancy("open", title="Python data", ids_of_skills=(skills[1]["id"],))
    resp = await client.get(
        "/vacancies/",
        params={
            "search": "python",
            "vacancy_status": "open",
            "id_of_skills": skills[0]["id"],
        },
        headers=hr.headers,
    )
    assert [v["title"] for v in resp.json()] == ["Python backend"]
    assert resp.headers["x-total-count"] == "1"


async def test_employee_pagination_counts_only_open(client, employee, make_vacancy):
    await create_vacancies(make_vacancy, ["Открытая 1", "Открытая 2"])
    await make_vacancy("draft", title="Черновик")
    resp = await client.get(
        "/vacancies/", params={"limit": 1}, headers=employee.headers
    )
    assert len(resp.json()) == 1
    assert resp.headers["x-total-count"] == "2"


async def test_applications_pagination_for_hr(client, hr, make_account, open_vacancy):
    for _ in range(3):
        user = await make_account()
        await client.post(
            "/applications/",
            json={"vacancy_id": open_vacancy["id"]},
            headers=user.headers,
        )
    resp = await client.get("/applications/", params={"limit": 2}, headers=hr.headers)
    assert len(resp.json()) == 2
    assert resp.headers["x-total-count"] == "3"
    resp = await client.get(
        "/applications/", params={"limit": 2, "offset": 2}, headers=hr.headers
    )
    assert len(resp.json()) == 1


async def test_my_applications_pagination(client, employee, make_vacancy):
    for title in ("Первая", "Вторая", "Третья"):
        vacancy = await make_vacancy("open", title=title)
        await client.post(
            "/applications/",
            json={"vacancy_id": vacancy["id"]},
            headers=employee.headers,
        )
    resp = await client.get(
        "/applications/my", params={"limit": 2}, headers=employee.headers
    )
    assert len(resp.json()) == 2
    assert resp.headers["x-total-count"] == "3"


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 101}, {"offset": -1}])
async def test_applications_invalid_pagination(client, hr, params):
    resp = await client.get("/applications/", params=params, headers=hr.headers)
    assert resp.status_code == 422


async def test_search_by_several_words(client, hr, make_vacancy):
    await make_vacancy(title="Python backend разработчик")
    await make_vacancy(title="Python аналитик")
    resp = await client.get(
        "/vacancies/", params={"search": "backend  python"}, headers=hr.headers
    )
    assert [v["title"] for v in resp.json()] == ["Python backend разработчик"]


async def test_link_header(client, hr, make_vacancy):
    for number in range(5):
        await make_vacancy(title=f"Вакансия {number}")
    resp = await client.get(
        "/vacancies/", params={"limit": 2, "offset": 2}, headers=hr.headers
    )
    link = resp.headers["link"]
    for rel in ("first", "prev", "next", "last"):
        assert f'rel="{rel}"' in link
    resp = await client.get(
        "/vacancies/", params={"limit": 2, "offset": 4}, headers=hr.headers
    )
    assert 'rel="next"' not in resp.headers["link"]
    assert 'rel="prev"' in resp.headers["link"]


async def test_link_header_keeps_other_params(client, hr, make_vacancy):
    for number in range(3):
        await make_vacancy(title=f"Аналитик {number}")
    resp = await client.get(
        "/vacancies/",
        params={"search": "аналитик", "limit": 1, "offset": 1},
        headers=hr.headers,
    )
    link = resp.headers["link"]
    assert "search=%D0%B0%D0%BD%D0%B0%D0%BB%D0%B8%D1%82%D0%B8%D0%BA" in link
    assert "limit=1&offset=2>" in link
