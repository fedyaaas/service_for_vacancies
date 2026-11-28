from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from app.core.config import settings
from app.core.database import SessionDep, async_session
from app.routers import (
    applications,
    auth,
    departments,
    skills,
    stats,
    users,
    vacancies,
)
from app.services import user as user_service


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """При старте создает первого администратора из настроек"""
    if settings.admin_email and settings.admin_password:
        async with async_session() as session:
            await user_service.ensure_admin(
                session,
                settings.admin_email,
                settings.admin_password,
                settings.admin_full_name,
            )
    yield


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
app.include_router(stats.router)


@app.get("/", tags=["Служебное"])
async def root() -> dict[str, str]:
    """Проверка, что сервис работает"""
    return {"message": "Сервис вакансий работает"}


@app.get("/health/db", tags=["Служебное"])
async def check_db(session: SessionDep) -> dict[str, str]:
    """Проверка связи с БД"""
    await session.execute(text("SELECT 1"))
    return {"database": "ok"}
