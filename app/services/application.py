from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.pagination import Pagination
from app.models import Application, ApplicationStatus
from app.schemas.application import ApplicationCreate

STATUS_TRANSITIONS = {
    ApplicationStatus.SUBMITTED: {
        ApplicationStatus.IN_REVIEW,
        ApplicationStatus.ACCEPTED,
        ApplicationStatus.REJECTED,
    },
    ApplicationStatus.IN_REVIEW: {
        ApplicationStatus.ACCEPTED,
        ApplicationStatus.REJECTED,
    },
    ApplicationStatus.ACCEPTED: set(),
    ApplicationStatus.REJECTED: set(),
}
FINAL_STATUSES = {
    status for status, allowed in STATUS_TRANSITIONS.items() if not allowed
}


def can_change_status(current: ApplicationStatus, new: ApplicationStatus) -> bool:
    return new in STATUS_TRANSITIONS[current]


async def get_application(
    session: AsyncSession, id_of_applications: int
) -> Application | None:
    return await session.get(Application, id_of_applications)


async def get_user_application(
    session: AsyncSession, id_of_vacancies: int, id_of_users: int
) -> Application | None:
    query = select(Application).where(
        Application.vacancy_id == id_of_vacancies, Application.user_id == id_of_users
    )
    return await session.scalar(query)


async def get_applications(
    session: AsyncSession,
    page: Pagination,
    id_of_vacancies: int | None = None,
    id_of_users: int | None = None,
) -> tuple[list[Application], int]:
    query = select(Application)
    if id_of_vacancies is not None:
        query = query.where(Application.vacancy_id == id_of_vacancies)
    if id_of_users is not None:
        query = query.where(Application.user_id == id_of_users)
    total = await session.scalar(select(func.count()).select_from(query.subquery()))
    query = (
        query.order_by(Application.created_at.desc(), Application.id.desc())
        .limit(page.limit)
        .offset(page.offset)
    )
    result = await session.scalars(query)
    return list(result), total


async def create_application(
    session: AsyncSession, data: ApplicationCreate, id_of_users: int
) -> Application:
    application = Application(
        vacancy_id=data.vacancy_id, user_id=id_of_users, cover_letter=data.cover_letter
    )
    session.add(application)
    await session.commit()
    await session.refresh(application)
    return application


async def set_status(
    session: AsyncSession, application: Application, status: ApplicationStatus
) -> Application:
    application.status = status
    await session.commit()
    await session.refresh(application)
    return application


async def delete_application(session: AsyncSession, application: Application) -> None:
    await session.delete(application)
    await session.commit()
