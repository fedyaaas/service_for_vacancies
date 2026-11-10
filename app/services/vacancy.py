from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Skill, Vacancy, VacancyStatus
from app.schemas.vacancy import VacancyCreate, VacancyUpdate


async def get_vacancies(
    session: AsyncSession,
    vacancy_status: VacancyStatus | None,
    department_id: int | None,
) -> list[Vacancy]:
    """Возвращаем вакансии с фильтрами по статусу и отделу"""
    query = select(Vacancy).order_by(Vacancy.created_at.desc())
    if vacancy_status is not None:
        query = query.where(Vacancy.status == vacancy_status)
    if department_id is not None:
        query = query.where(Vacancy.department_id == department_id)
    result = await session.scalars(query)
    return list(result)


async def get_vacancy(session: AsyncSession, vacancy_id: int) -> Vacancy | None:
    """Возвращаем вакансию по id или None"""
    return await session.get(Vacancy, vacancy_id)


async def create_vacancy(
    session: AsyncSession, data: VacancyCreate, author_id: int, skills: list[Skill]
) -> Vacancy:
    """Создаем вакансию в статусе черновика"""
    vacancy = Vacancy(
        title=data.title,
        description=data.description,
        department_id=data.department_id,
        created_by_id=author_id,
        skills=skills,
    )
    session.add(vacancy)
    await session.commit()
    await session.refresh(vacancy)
    return vacancy


async def update_vacancy(
    session: AsyncSession,
    vacancy: Vacancy,
    data: VacancyUpdate,
    skills: list[Skill] | None,
) -> Vacancy:
    """Меняем переданные поля вакансии"""
    changes = data.model_dump(exclude_none=True, exclude={"skill_ids"})
    for field, value in changes.items():
        setattr(vacancy, field, value)
    if skills is not None:
        vacancy.skills = skills
    await session.commit()
    await session.refresh(vacancy)
    return vacancy


async def delete_vacancy(session: AsyncSession, vacancy: Vacancy) -> None:
    """Удаляем вакансию вместе с откликами"""
    await session.delete(vacancy)
    await session.commit()
