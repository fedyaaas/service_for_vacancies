from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.pagination import Pagination
from app.models import Skill, User, UserRole, Vacancy, VacancyStatus
from app.schemas.vacancy import VacancyCreate, VacancySort, VacancyUpdate
from app.services import application as application_service

SORT_ORDER = {
    VacancySort.NEWEST: (Vacancy.created_at.desc(), Vacancy.id.desc()),
    VacancySort.OLDEST: (Vacancy.created_at.asc(), Vacancy.id.asc()),
    VacancySort.TITLE: (Vacancy.title.asc(), Vacancy.id.asc()),
}
UPDATABLE_FIELDS = ("title", "description", "status", "department_id")
STATUS_TRANSITIONS = {
    VacancyStatus.DRAFT: {VacancyStatus.OPEN, VacancyStatus.CLOSED},
    VacancyStatus.OPEN: {VacancyStatus.CLOSED},
    VacancyStatus.CLOSED: {VacancyStatus.OPEN},
}
MAX_SEARCH_WORDS = 5


def can_change_status(current: VacancyStatus, new: VacancyStatus) -> bool:
    return current == new or new in STATUS_TRANSITIONS[current]


def escape_like(text: str) -> str:
    result = []
    for char in text:
        if char in ("\\", "%", "_"):
            result.append("\\")
        result.append(char)
    return "".join(result)


def split_search(text: str, max_words: int = MAX_SEARCH_WORDS) -> list[str]:
    words: list[str] = []
    seen: set[str] = set()
    for word in text.split():
        key = word.lower()
        if key not in seen:
            seen.add(key)
            words.append(word)
        if len(words) == max_words:
            break
    return words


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
        # каждое слово запроса должно встретиться в названии или в описании
        for word in split_search(search):
            pattern = f"%{escape_like(word)}%"
            query = query.where(
                or_(
                    Vacancy.title.ilike(pattern, escape="\\"),
                    Vacancy.description.ilike(pattern, escape="\\"),
                )
            )
    total = await session.scalar(select(func.count()).select_from(query.subquery()))
    query = query.order_by(*SORT_ORDER[sort]).limit(page.limit).offset(page.offset)
    result = await session.scalars(query)
    return list(result), total


async def get_vacancy(session: AsyncSession, id_of_vacancies: int) -> Vacancy | None:
    return await session.get(Vacancy, id_of_vacancies)


async def can_view(session: AsyncSession, user: User, vacancy: Vacancy) -> bool:
    if user.role != UserRole.EMPLOYEE:
        return True
    if vacancy.status == VacancyStatus.OPEN:
        return True
    if vacancy.status == VacancyStatus.CLOSED:
        application = await application_service.get_user_application(
            session, vacancy.id, user.id
        )
        return application is not None
    return False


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


def sync_skills(vacancy: Vacancy, new_skills: list[Skill]) -> bool:
    # меняем только разницу между старым и новым набором навыков;
    # словарь по id даёт O(n + m) вместо попарного сравнения списков
    new_by_id = {skill.id: skill for skill in new_skills}
    kept_ids: set[int] = set()
    changed = False
    for index in range(len(vacancy.skills) - 1, -1, -1):
        id_of_skills = vacancy.skills[index].id
        if id_of_skills in new_by_id:
            kept_ids.add(id_of_skills)
        else:
            del vacancy.skills[index]
            changed = True
    for id_of_skills, skill in new_by_id.items():
        if id_of_skills not in kept_ids:
            vacancy.skills.append(skill)
            changed = True
    return changed


async def update_vacancy(
    session: AsyncSession,
    vacancy: Vacancy,
    data: VacancyUpdate,
    skills: list[Skill] | None,
) -> Vacancy:
    changed = False
    for field in UPDATABLE_FIELDS:
        new_value = getattr(data, field)
        if new_value is not None and getattr(vacancy, field) != new_value:
            setattr(vacancy, field, new_value)
            changed = True
    if skills is not None and sync_skills(vacancy, skills):
        changed = True
    if changed:
        await session.commit()
        await session.refresh(vacancy)
    return vacancy


async def delete_vacancy(session: AsyncSession, vacancy: Vacancy) -> None:
    await session.delete(vacancy)
    await session.commit()
