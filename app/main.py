import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from redis.asyncio import Redis
from sqlalchemy import text

from app.core.config import settings
from app.core.database import SessionDep, async_session
from app.routers import (
    applications,
    auth,
    departments,
    notifications,
    skills,
    stats,
    users,
    vacancies,
)
from app.services import user as user_service


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    redis = None
    if settings.redis_url:
        redis = Redis.from_url(settings.redis_url, decode_responses=True)
    application.state.redis = redis
    if settings.admin_email and settings.admin_password:
        async with async_session() as session:
            await user_service.ensure_admin(
                session,
                settings.admin_email,
                settings.admin_password,
                settings.admin_full_name,
            )
    yield
    application.state.redis = None
    if redis is not None:
        await redis.aclose()


app = FastAPI(
    title="Сервис вакансий",
    description="Внутренний сервис вакансий компании",
    version="1.0.0",
    lifespan=lifespan,
)
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(departments.router)
app.include_router(skills.router)
app.include_router(vacancies.router)
app.include_router(applications.router)
app.include_router(notifications.router)
app.include_router(stats.router)


@app.get("/", tags=["Служебное"])
async def root() -> dict[str, str]:
    return {"message": "Сервис вакансий работает"}


@app.get("/health/db", tags=["Служебное"])
async def check_db(session: SessionDep) -> dict[str, str | float]:
    started = time.perf_counter()
    await session.execute(text("SELECT 1"))
    elapsed_ms = (time.perf_counter() - started) * 1000
    return {"database": "ok", "latency_ms": round(elapsed_ms, 2)}
