"""Тесты создания первого администратора при старте"""

from sqlalchemy import func, select

from app import main
from app.core.config import settings
from app.models import User, UserRole
from app.services import user as user_service


async def test_ensure_admin_creates_admin(client, session_factory):
    async with session_factory() as session:
        admin = await user_service.ensure_admin(
            session, "Boss@Example.com", "password123", "Босс Боссов"
        )
    assert admin.role == UserRole.ADMIN
    assert admin.email == "boss@example.com"
    resp = await client.post(
        "/auth/login", data={"username": "boss@example.com", "password": "password123"}
    )
    assert resp.status_code == 200
    headers = {"Authorization": f"Bearer {resp.json()['access_token']}"}
    resp = await client.get("/auth/me", headers=headers)
    assert resp.json()["role"] == "admin"


async def test_ensure_admin_is_idempotent(session_factory):
    async with session_factory() as session:
        await user_service.ensure_admin(
            session, "boss@example.com", "password123", "Босс"
        )
        again = await user_service.ensure_admin(
            session, "boss@example.com", "other-password", "Другой"
        )
        total = await session.scalar(select(func.count()).select_from(User))
    assert again is None
    assert total == 1


async def test_lifespan_creates_admin(client, session_factory, monkeypatch):
    monkeypatch.setattr(main, "async_session", session_factory)
    monkeypatch.setattr(settings, "admin_email", "root@example.com")
    monkeypatch.setattr(settings, "admin_password", "password123")
    async with main.lifespan(main.app):
        pass
    resp = await client.post(
        "/auth/login", data={"username": "root@example.com", "password": "password123"}
    )
    assert resp.status_code == 200


async def test_lifespan_without_settings_creates_nobody(session_factory, monkeypatch):
    monkeypatch.setattr(main, "async_session", session_factory)
    monkeypatch.setattr(settings, "admin_email", None)
    monkeypatch.setattr(settings, "admin_password", None)
    async with main.lifespan(main.app):
        pass
    async with session_factory() as session:
        total = await session.scalar(select(func.count()).select_from(User))
    assert total == 0
