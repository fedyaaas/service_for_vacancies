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
    id_of_departments: int | None = None,
    id_of_skills: int | None = None,
    search: str | None = None,
    sort: VacancySort = VacancySort.NEWEST,
) -> tuple[list[Vacancy], int]:
    query = select(Vacancy)
    if vacancy_status is not None:
        query = query.where(Vacancy.status == vacancy_status)
    if id_of_departments is not None:
        query = query.where(Vacancy.department_id == id_of_departments)
    if id_of_skills is not None:
        query = query.where(Vacancy.skills.any(Skill.id == id_of_skills))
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


async def get_vacancy(session: AsyncSession, id_of_vacancies: int) -> Vacancy | None:
    return await session.get(Vacancy, id_of_vacancies)


async def create_vacancy(
    session: AsyncSession, data: VacancyCreate, id_of_authors: int, skills: list[Skill]
) -> Vacancy:
    vacancy = Vacancy(
        title=data.title,
        description=data.description,
        department_id=data.department_id,
        created_by_id=id_of_authors,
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
    changes = data.model_dump(exclude_none=True, exclude={"skill_ids"})
    for field, value in changes.items():
        setattr(vacancy, field, value)
    if skills is not None:
        vacancy.skills = skills
    await session.commit()
    await session.refresh(vacancy)
    return vacancy


async def delete_vacancy(session: AsyncSession, vacancy: Vacancy) -> None:
    await session.delete(vacancy)
    await session.commit()
