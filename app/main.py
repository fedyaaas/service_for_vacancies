import time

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


class Lifespan:
    # то же, что функция с @asynccontextmanager, но написано вручную:
    # __aenter__ выполняется при запуске приложения, __aexit__ при остановке,
    # причём __aexit__ сработает, даже если приложение упало с ошибкой
    def __init__(self, application: FastAPI) -> None:
        self.application = application
        self.redis: Redis | None = None

    async def __aenter__(self) -> None:
        if settings.redis_url:
            self.redis = Redis.from_url(settings.redis_url, decode_responses=True)
        self.application.state.redis = self.redis
        if settings.admin_email and settings.admin_password:
            async with async_session() as session:
                await user_service.ensure_admin(
                    session,
                    settings.admin_email,
                    settings.admin_password,
                    settings.admin_full_name,
                )

    async def __aexit__(self, *exc_info: object) -> None:
        self.application.state.redis = None
        if self.redis is not None:
            await self.redis.aclose()


app = FastAPI(
    title="Сервис вакансий",
    description="Внутренний сервис вакансий компании",
    version="1.0.0",
    lifespan=Lifespan,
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
