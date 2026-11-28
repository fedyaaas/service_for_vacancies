from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.pagination import Pagination
from app.models import Application, ApplicationStatus
from app.schemas.application import ApplicationCreate


async def get_application(
    session: AsyncSession, application_id: int
) -> Application | None:
    """Возвращает отклик по id или None"""
    return await session.get(Application, application_id)


async def get_user_application(
    session: AsyncSession, vacancy_id: int, user_id: int
) -> Application | None:
    """Ищет отклик пользователя на вакансию"""
    query = select(Application).where(
        Application.vacancy_id == vacancy_id, Application.user_id == user_id
    )
    return await session.scalar(query)


async def get_applications(
    session: AsyncSession,
    page: Pagination,
    vacancy_id: int | None = None,
    user_id: int | None = None,
) -> tuple[list[Application], int]:
    """Возвращает страницу откликов с фильтрами и общее число найденных"""
    query = select(Application)
    if vacancy_id is not None:
        query = query.where(Application.vacancy_id == vacancy_id)
    if user_id is not None:
        query = query.where(Application.user_id == user_id)
    total = await session.scalar(select(func.count()).select_from(query.subquery()))
    query = (
        query.order_by(Application.created_at.desc(), Application.id.desc())
        .limit(page.limit)
        .offset(page.offset)
    )
    result = await session.scalars(query)
    return list(result), total


async def create_application(
    session: AsyncSession, data: ApplicationCreate, user_id: int
) -> Application:
    """Создает отклик со статусом «подан»"""
    application = Application(
        vacancy_id=data.vacancy_id, user_id=user_id, cover_letter=data.cover_letter
    )
    session.add(application)
    await session.commit()
    await session.refresh(application)
    return application


async def set_status(
    session: AsyncSession, application: Application, status: ApplicationStatus
) -> Application:
    """Меняет статус отклика"""
    application.status = status
    await session.commit()
    await session.refresh(application)
    return application


async def delete_application(session: AsyncSession, application: Application) -> None:
    """Удаляет отклик"""
    await session.delete(application)
    await session.commit()
