"""Тесты уведомлений через Redis"""

import asyncio
from types import SimpleNamespace

import pytest
from redis.exceptions import ConnectionError as RedisConnectionError

from app import main
from app.core.config import settings
from app.core.redis import get_redis
from app.main import app as fastapi_app
from app.routers.notifications import stream_notifications
from app.schemas.notification import NotificationType
from app.services.notification import event_stream, notify


class BrokenRedis:
    """Имитация недоступного Redis, любое обращение вызывает ошибку"""

    def __getattr__(self, name):
        raise RedisConnectionError("Redis недоступен")


async def apply(client, account, vacancy_id):
    """Отправляет отклик от имени пользователя"""
    resp = await client.post(
        "/applications/", json={"vacancy_id": vacancy_id}, headers=account.headers
    )
    return resp


async def test_notifications_disabled_without_redis(client, employee):
    for method, url in (
        ("GET", "/notifications/"),
        ("DELETE", "/notifications/"),
        ("GET", "/notifications/stream"),
    ):
        resp = await client.request(method, url, headers=employee.headers)
        assert resp.status_code == 503


async def test_notifications_require_token(client, redis_client):
    for url in ("/notifications/", "/notifications/stream"):
        resp = await client.get(url)
        assert resp.status_code == 401
    resp = await client.delete("/notifications/")
    assert resp.status_code == 401


async def test_new_application_notifies_vacancy_author(
    client, hr, employee, open_vacancy, redis_client
):
    created = (await apply(client, employee, open_vacancy["id"])).json()
    resp = await client.get("/notifications/", headers=hr.headers)
    assert resp.status_code == 200
    assert resp.headers["x-total-count"] == "1"
    note = resp.json()[0]
    assert note["type"] == "new_application"
    assert note["vacancy_id"] == open_vacancy["id"]
    assert note["application_id"] == created["id"]
    assert open_vacancy["title"] in note["text"]
    resp = await client.get("/notifications/", headers=employee.headers)
    assert resp.json() == []


async def test_status_change_notifies_applicant(
    client, hr, employee, open_vacancy, redis_client
):
    created = (await apply(client, employee, open_vacancy["id"])).json()
    url = f"/applications/{created['id']}/status"
    await client.patch(url, json={"status": "in_review"}, headers=hr.headers)
    await client.patch(url, json={"status": "accepted"}, headers=hr.headers)
    resp = await client.get("/notifications/", headers=employee.headers)
    notes = resp.json()
    assert [n["type"] for n in notes] == ["status_changed", "status_changed"]
    assert "принят" in notes[0]["text"]
    assert "на рассмотрении" in notes[1]["text"]
    assert resp.headers["x-total-count"] == "2"


async def test_failed_requests_do_not_notify(
    client, hr, employee, make_vacancy, redis_client
):
    draft = await make_vacancy("draft")
    opened = await make_vacancy("open", title="Открытая")
    assert (await apply(client, employee, draft["id"])).status_code == 400
    assert (await apply(client, employee, opened["id"])).status_code == 201
    assert (await apply(client, employee, opened["id"])).status_code == 409
    resp = await client.get("/notifications/", headers=hr.headers)
    assert resp.headers["x-total-count"] == "1"


async def test_notifications_pagination(
    client, hr, make_account, open_vacancy, redis_client
):
    for _ in range(3):
        await apply(client, await make_account(), open_vacancy["id"])
    resp = await client.get("/notifications/", params={"limit": 2}, headers=hr.headers)
    assert len(resp.json()) == 2
    assert resp.headers["x-total-count"] == "3"
    resp = await client.get(
        "/notifications/", params={"limit": 2, "offset": 2}, headers=hr.headers
    )
    assert len(resp.json()) == 1
    resp = await client.get("/notifications/", params={"limit": 0}, headers=hr.headers)
    assert resp.status_code == 422


async def test_clear_notifications(client, hr, employee, open_vacancy, redis_client):
    await apply(client, employee, open_vacancy["id"])
    resp = await client.delete("/notifications/", headers=hr.headers)
    assert resp.status_code == 204
    resp = await client.get("/notifications/", headers=hr.headers)
    assert resp.json() == []
    assert resp.headers["x-total-count"] == "0"


async def test_applying_works_when_redis_is_down(client, employee, open_vacancy):
    fastapi_app.dependency_overrides[get_redis] = lambda: BrokenRedis()
    resp = await apply(client, employee, open_vacancy["id"])
    assert resp.status_code == 201


async def test_reading_fails_with_503_when_redis_is_down(client, employee):
    fastapi_app.dependency_overrides[get_redis] = lambda: BrokenRedis()
    resp = await client.get("/notifications/", headers=employee.headers)
    assert resp.status_code == 503
    resp = await client.delete("/notifications/", headers=employee.headers)
    assert resp.status_code == 503


async def test_notify_without_redis_does_nothing():
    await notify(None, 1, NotificationType.NEW_APPLICATION, "Текст", 1, 1)


async def test_notify_swallows_redis_errors():
    await notify(BrokenRedis(), 1, NotificationType.NEW_APPLICATION, "Текст", 1, 1)


async def test_notification_limit_per_user(redis_client):
    for number in range(105):
        await notify(
            redis_client, 1, NotificationType.NEW_APPLICATION, f"Текст {number}", 1, 1
        )
    assert await redis_client.llen("notifications:1") == 100


async def test_event_stream_delivers_published_notification(redis_client):
    stream = event_stream(redis_client, 7, ping_seconds=1)
    assert await anext(stream) == ": connected\n\n"
    await notify(redis_client, 7, NotificationType.NEW_APPLICATION, "Привет", 1, 2)
    chunk = await asyncio.wait_for(anext(stream), 5)
    assert chunk.startswith("data: ")
    assert "Привет" in chunk
    await stream.aclose()


async def test_event_stream_sends_ping_when_idle(redis_client):
    stream = event_stream(redis_client, 8, ping_seconds=0.1)
    assert await anext(stream) == ": connected\n\n"
    assert await asyncio.wait_for(anext(stream), 5) == ": ping\n\n"
    await stream.aclose()


async def test_stream_endpoint_returns_event_stream(redis_client):
    response = await stream_notifications(SimpleNamespace(id=5), redis_client)
    assert response.media_type == "text/event-stream"
    assert await anext(response.body_iterator) == ": connected\n\n"
    await response.body_iterator.aclose()


@pytest.mark.parametrize(
    "url, expected", [("redis://localhost:63790/1", True), (None, False)]
)
async def test_lifespan_manages_redis(monkeypatch, url, expected):
    monkeypatch.setattr(settings, "redis_url", url)
    monkeypatch.setattr(settings, "admin_email", None)
    monkeypatch.setattr(settings, "admin_password", None)
    async with main.lifespan(main.app):
        assert (main.app.state.redis is not None) is expected
    assert main.app.state.redis is None
