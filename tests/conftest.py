"""Общие фикстуры тестов, тестовая БД создается автоматически"""

import asyncio
import os
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

# значения по умолчанию нужны до импорта приложения
os.environ.setdefault(
    "DATABASE_URL", "postgresql+asyncpg://app:app@localhost:54329/vacancies"
)
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-pytest-0123456789abcdef")

from app.core.config import settings
from app.core.database import Base, get_session
from app.core.redis import get_redis
from app.main import app as fastapi_app
from app.models import User, UserRole

PASSWORD = "password123"
TEST_DB_NAME = "vacancies_test"
TEST_REDIS_URL = os.getenv("TEST_REDIS_URL", "redis://localhost:63790/1")
TEST_URL = make_url(settings.database_url).set(database=TEST_DB_NAME)


@dataclass
class Account:
    """Тестовый пользователь с готовым заголовком авторизации"""

    id: int
    email: str
    headers: dict[str, str]


async def _create_test_database() -> None:
    """Создает тестовую БД, если ее еще нет"""
    admin_url = TEST_URL.set(database="postgres")
    engine = create_async_engine(
        admin_url, isolation_level="AUTOCOMMIT", poolclass=NullPool
    )
    async with engine.connect() as conn:
        exists = await conn.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :name"),
            {"name": TEST_DB_NAME},
        )
        if not exists:
            await conn.execute(text(f'CREATE DATABASE "{TEST_DB_NAME}"'))
    await engine.dispose()


@pytest.fixture(scope="session", autouse=True)
def test_database() -> None:
    """Один раз за запуск готовит тестовую БД"""
    asyncio.run(_create_test_database())


@pytest.fixture
async def engine() -> AsyncIterator[AsyncEngine]:
    """Движок тестовой БД с чистыми таблицами для каждого теста"""
    engine = create_async_engine(TEST_URL, poolclass=NullPool)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest.fixture
def session_factory(engine: AsyncEngine) -> async_sessionmaker:
    """Фабрика сессий тестовой БД"""
    return async_sessionmaker(engine, expire_on_commit=False)


@pytest.fixture
async def client(session_factory: async_sessionmaker) -> AsyncIterator[AsyncClient]:
    """HTTP-клиент, подключенный к приложению и тестовой БД"""

    async def override_get_session():
        async with session_factory() as session:
            yield session

    fastapi_app.dependency_overrides[get_session] = override_get_session
    transport = ASGITransport(app=fastapi_app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    fastapi_app.dependency_overrides.clear()


@pytest.fixture
async def redis_client(client: AsyncClient) -> AsyncIterator[Redis]:
    """Клиент тестового Redis, подключенный к приложению"""
    redis = Redis.from_url(TEST_REDIS_URL, decode_responses=True)
    await redis.flushdb()
    fastapi_app.dependency_overrides[get_redis] = lambda: redis
    yield redis
    await redis.flushdb()
    await redis.aclose()


@pytest.fixture
def make_account(
    client: AsyncClient, session_factory: async_sessionmaker
) -> Callable[..., Awaitable[Account]]:
    """Фабрика пользователей с нужной ролью"""

    async def factory(
        role: UserRole = UserRole.EMPLOYEE, email: str | None = None
    ) -> Account:
        email = email or f"{role.value}-{uuid4().hex[:8]}@example.com"
        resp = await client.post(
            "/auth/register",
            json={"email": email, "password": PASSWORD, "full_name": "Тест Тестов"},
        )
        assert resp.status_code == 201, resp.text
        user_id = resp.json()["id"]
        if role != UserRole.EMPLOYEE:
            # роль через API выдает только админ, поэтому меняем ее в БД
            async with session_factory() as session:
                user = await session.get(User, user_id)
                user.role = role
                await session.commit()
        resp = await client.post(
            "/auth/login", data={"username": email, "password": PASSWORD}
        )
        assert resp.status_code == 200, resp.text
        token = resp.json()["access_token"]
        return Account(user_id, email, {"Authorization": f"Bearer {token}"})

    return factory


@pytest.fixture
async def employee(make_account) -> Account:
    """Сотрудник"""
    return await make_account(UserRole.EMPLOYEE)


@pytest.fixture
async def hr(make_account) -> Account:
    """HR"""
    return await make_account(UserRole.HR)


@pytest.fixture
async def admin(make_account) -> Account:
    """Администратор"""
    return await make_account(UserRole.ADMIN)


@pytest.fixture
async def department(client: AsyncClient, admin: Account) -> dict:
    """Отдел, созданный администратором"""
    resp = await client.post(
        "/departments/", json={"name": "Аналитика"}, headers=admin.headers
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


@pytest.fixture
async def skills(client: AsyncClient, admin: Account) -> list[dict]:
    """Два навыка, созданные администратором"""
    result = []
    for name in ("Python", "SQL"):
        resp = await client.post("/skills/", json={"name": name}, headers=admin.headers)
        assert resp.status_code == 201, resp.text
        result.append(resp.json())
    return result


@pytest.fixture
def make_vacancy(
    client: AsyncClient, hr: Account, department: dict
) -> Callable[..., Awaitable[dict]]:
    """Фабрика вакансий нужного статуса"""

    async def factory(
        status: str = "draft",
        title: str = "Python-разработчик",
        department_id: int | None = None,
        skill_ids: tuple[int, ...] = (),
    ) -> dict:
        body = {
            "title": title,
            "description": "Разработка внутренних сервисов",
            "department_id": department_id or department["id"],
            "skill_ids": list(skill_ids),
        }
        resp = await client.post("/vacancies/", json=body, headers=hr.headers)
        assert resp.status_code == 201, resp.text
        vacancy = resp.json()
        if status != "draft":
            resp = await client.patch(
                f"/vacancies/{vacancy['id']}",
                json={"status": status},
                headers=hr.headers,
            )
            assert resp.status_code == 200, resp.text
            vacancy = resp.json()
        return vacancy

    return factory


@pytest.fixture
async def open_vacancy(make_vacancy) -> dict:
    """Открытая вакансия"""
    return await make_vacancy("open")
