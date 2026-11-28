from fastapi import APIRouter, HTTPException, Query, Response, status

from app.core.database import SessionDep
from app.core.deps import CurrentUser, HRUser
from app.core.pagination import PaginationDep
from app.models import Skill, UserRole, VacancyStatus
from app.schemas.vacancy import (
    VacancyCreate,
    VacancyRead,
    VacancySort,
    VacancyUpdate,
)
from app.services import department as department_service
from app.services import skill as skill_service
from app.services import vacancy as service

router = APIRouter(prefix="/vacancies", tags=["Вакансии"])


async def check_department(session: SessionDep, department_id: int) -> None:
    """Проверяет, что отдел существует"""
    if await department_service.get_department(session, department_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Отдел не найден")


async def load_skills(session: SessionDep, skill_ids: list[int]) -> list[Skill]:
    """Загружает навыки по id, проверяет, что все существуют"""
    skills = await skill_service.get_skills_by_ids(session, skill_ids)
    if len(skills) != len(set(skill_ids)):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Навык не найден")
    return skills


@router.get("/", response_model=list[VacancyRead])
async def list_vacancies(
    session: SessionDep,
    user: CurrentUser,
    page: PaginationDep,
    response: Response,
    vacancy_status: VacancyStatus | None = None,
    department_id: int | None = None,
    skill_id: int | None = None,
    search: str | None = Query(default=None, min_length=1, max_length=100),
    sort: VacancySort = VacancySort.NEWEST,
):
    """Список вакансий с поиском и страницами, сотрудник видит только открытые"""
    if user.role == UserRole.EMPLOYEE:
        vacancy_status = VacancyStatus.OPEN
    vacancies, total = await service.get_vacancies(
        session, page, vacancy_status, department_id, skill_id, search, sort
    )
    response.headers["X-Total-Count"] = str(total)
    return vacancies


@router.get("/{vacancy_id}", response_model=VacancyRead)
async def read_vacancy(vacancy_id: int, session: SessionDep, user: CurrentUser):
    """Вакансия по id"""
    vacancy = await service.get_vacancy(session, vacancy_id)
    hidden = user.role == UserRole.EMPLOYEE and vacancy and vacancy.status != "open"
    if vacancy is None or hidden:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Вакансия не найдена")
    return vacancy


@router.post("/", response_model=VacancyRead, status_code=status.HTTP_201_CREATED)
async def create_vacancy(data: VacancyCreate, session: SessionDep, user: HRUser):
    """Создание вакансии (только для HR или админа)"""
    await check_department(session, data.department_id)
    skills = await load_skills(session, data.skill_ids)
    return await service.create_vacancy(session, data, user.id, skills)


@router.patch("/{vacancy_id}", response_model=VacancyRead)
async def update_vacancy(
    vacancy_id: int, data: VacancyUpdate, session: SessionDep, _: HRUser
):
    """Изменение вакансии (только для HR или админа)"""
    vacancy = await service.get_vacancy(session, vacancy_id)
    if vacancy is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Вакансия не найдена")
    if data.department_id is not None:
        await check_department(session, data.department_id)
    skills = None
    if data.skill_ids is not None:
        skills = await load_skills(session, data.skill_ids)
    return await service.update_vacancy(session, vacancy, data, skills)


@router.delete("/{vacancy_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_vacancy(vacancy_id: int, session: SessionDep, _: HRUser) -> None:
    """Удаление вакансии (только для HR или админа)"""
    vacancy = await service.get_vacancy(session, vacancy_id)
    if vacancy is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Вакансия не найдена")
    await service.delete_vacancy(session, vacancy)
