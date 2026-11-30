"""Сквозной E2E-тест, работает с запущенным сервисом по HTTP

Перед запуском поднимите сервис командой docker compose up -d
Запуск pytest examples -v
"""

import os
from uuid import uuid4

import httpx
import pytest

BASE_URL = os.getenv("E2E_BASE_URL", "http://localhost:8000")
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@example.com")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin12345")
PASSWORD = "password123"


@pytest.fixture(scope="module")
def http():
    """HTTP-клиент, тест пропускается, если сервис недоступен"""
    with httpx.Client(base_url=BASE_URL, timeout=15) as client:
        try:
            client.get("/")
        except httpx.TransportError:
            pytest.skip(f"Сервис недоступен по адресу {BASE_URL}")
        yield client


def expect(resp: httpx.Response, code: int) -> dict | list | None:
    """Проверяет код ответа и возвращает тело"""
    assert resp.status_code == code, (
        f"{resp.request.url} {resp.status_code} {resp.text}"
    )
    return resp.json() if resp.content else None


def login(http: httpx.Client, email: str, password: str) -> dict[str, str]:
    """Входит в сервис и возвращает заголовок авторизации"""
    resp = http.post("/auth/login", data={"username": email, "password": password})
    token = expect(resp, 200)["access_token"]
    return {"Authorization": f"Bearer {token}"}


def register(http: httpx.Client, name: str) -> dict:
    """Регистрирует нового сотрудника с уникальным email"""
    email = f"{name}-{uuid4().hex[:8]}@example.com"
    body = {"email": email, "password": PASSWORD, "full_name": f"Тест {name}"}
    user = expect(http.post("/auth/register", json=body), 201)
    return {**user, "headers": login(http, email, PASSWORD)}


def test_full_hiring_flow(http):
    suffix = uuid4().hex[:8]

    # администратор готовит справочники
    admin = login(http, ADMIN_EMAIL, ADMIN_PASSWORD)
    department = expect(
        http.post("/departments/", json={"name": f"Аналитика {suffix}"}, headers=admin),
        201,
    )
    skill = expect(
        http.post("/skills/", json={"name": f"Python {suffix}"}, headers=admin), 201
    )

    # сотрудники регистрируются, одного администратор делает HR
    hr = register(http, "hr")
    employee = register(http, "employee")
    other = register(http, "other")
    role = {"role": "hr"}
    expect(http.patch(f"/users/{hr['id']}/role", json=role, headers=admin), 200)

    # HR создает вакансию, пока она черновик, сотрудник ее не видит
    body = {
        "title": f"Аналитик данных {suffix}",
        "description": "Анализ данных внутренних сервисов компании",
        "department_id": department["id"],
        "skill_ids": [skill["id"]],
    }
    vacancy = expect(http.post("/vacancies/", json=body, headers=hr["headers"]), 201)
    assert vacancy["status"] == "draft"
    url = f"/vacancies/{vacancy['id']}"
    expect(http.get(url, headers=employee["headers"]), 404)
    application = {"vacancy_id": vacancy["id"], "cover_letter": "Хочу в команду"}
    expect(
        http.post("/applications/", json=application, headers=employee["headers"]), 400
    )

    # HR открывает вакансию, сотрудник ее видит и откликается
    opened = expect(
        http.patch(url, json={"status": "open"}, headers=hr["headers"]), 200
    )
    assert opened["status"] == "open"
    visible = expect(http.get("/vacancies/", headers=employee["headers"]), 200)
    assert vacancy["id"] in [item["id"] for item in visible]
    created = expect(
        http.post("/applications/", json=application, headers=employee["headers"]), 201
    )
    assert created["status"] == "submitted"
    assert created["user_id"] == employee["id"]

    # автор вакансии получает уведомление о новом отклике
    notes = expect(http.get("/notifications/", headers=hr["headers"]), 200)
    assert notes[0]["type"] == "new_application"
    assert notes[0]["application_id"] == created["id"]

    # повторный отклик запрещен, чужой статус сотрудник менять не может
    expect(
        http.post("/applications/", json=application, headers=employee["headers"]), 409
    )
    status_url = f"/applications/{created['id']}/status"
    review = {"status": "in_review"}
    expect(http.patch(status_url, json=review, headers=employee["headers"]), 403)

    # HR видит отклик и рассматривает его
    listed = expect(
        http.get(
            "/applications/",
            params={"vacancy_id": vacancy["id"]},
            headers=hr["headers"],
        ),
        200,
    )
    assert [item["id"] for item in listed] == [created["id"]]
    expect(http.patch(status_url, json=review, headers=hr["headers"]), 200)
    expect(
        http.delete(f"/applications/{created['id']}", headers=employee["headers"]), 409
    )
    accepted = {"status": "accepted"}
    expect(http.patch(status_url, json=accepted, headers=hr["headers"]), 200)
    expect(http.patch(status_url, json=review, headers=hr["headers"]), 409)

    # сотрудник видит итоговый статус в своих откликах и получает уведомление
    mine = expect(http.get("/applications/my", headers=employee["headers"]), 200)
    assert [item["status"] for item in mine] == ["accepted"]
    notes = expect(http.get("/notifications/", headers=employee["headers"]), 200)
    assert notes[0]["type"] == "status_changed"
    assert "принят" in notes[0]["text"]

    # HR видит сводную статистику
    stats = expect(http.get("/stats/", headers=hr["headers"]), 200)
    assert stats["applications_by_status"]["accepted"] >= 1

    # после закрытия вакансии новые отклики не принимаются
    closed = {"status": "closed"}
    expect(http.patch(url, json=closed, headers=hr["headers"]), 200)
    expect(http.post("/applications/", json=application, headers=other["headers"]), 400)
