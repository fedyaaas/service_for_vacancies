from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.pagination import Pagination
from app.models import Skill, Vacancy, VacancyStatus
from app.schemas.vacancy import VacancyCreate, VacancySort, VacancyUpdate

SORT_ORDER = {
    VacancySort.NEWEST: (Vacancy.created_at.desc(), Vacancy.id.desc()),
    VacancySort.OLDEST: (Vacancy.created_at.asc(), Vacancy.id.asc()),
    VacancySort.TITLE: (Vacancy.title.asc(), Vacancy.id.asc()),
}


async def get_vacancies(
    session: AsyncSession,
    page: Pagination,
    vacancy_status: VacancyStatus | None = None,
    department_id: int | None = None,
    skill_id: int | None = None,
    search: str | None = None,
    sort: VacancySort = VacancySort.NEWEST,
) -> tuple[list[Vacancy], int]:
    """Возвращаем страницу вакансий с фильтрами и общее число найденных"""
    query = select(Vacancy)
    if vacancy_status is not None:
        query = query.where(Vacancy.status == vacancy_status)
    if department_id is not None:
        query = query.where(Vacancy.department_id == department_id)
    if skill_id is not None:
        query = query.where(Vacancy.skills.any(Skill.id == skill_id))
    if search:
        query = query.where(
            or_(
                Vacancy.title.icontains(search, autoescape=True),
                Vacancy.description.icontains(search, autoescape=True),
            )
        )
    total = await session.scalar(select(func.count()).select_from(query.subquery()))
    query = query.order_by(*SORT_ORDER[sort]).limit(page.limit).offset(page.offset)
    result = await session.scalars(query)
    return list(result), total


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
