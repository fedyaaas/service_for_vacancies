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


async def check_department(session: SessionDep, id_of_departments: int) -> None:
    if await department_service.get_department(session, id_of_departments) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Отдел не найден")


async def load_skills(session: SessionDep, ids_of_skills: list[int]) -> list[Skill]:
    skills = await skill_service.get_skills_by_ids(session, ids_of_skills)
    if len(skills) != len(set(ids_of_skills)):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Навык не найден")
    return skills


@router.get("/", response_model=list[VacancyRead])
async def list_vacancies(
    session: SessionDep,
    user: CurrentUser,
    page: PaginationDep,
    response: Response,
    vacancy_status: VacancyStatus | None = None,
    id_of_departments: int | None = None,
    id_of_skills: int | None = None,
    search: str | None = Query(default=None, min_length=1, max_length=100),
    sort: VacancySort = VacancySort.NEWEST,
):
    if user.role == UserRole.EMPLOYEE:
        vacancy_status = VacancyStatus.OPEN
    vacancies, total = await service.get_vacancies(
        session, page, vacancy_status, id_of_departments, id_of_skills, search, sort
    )
    response.headers["X-Total-Count"] = str(total)
    return vacancies


@router.get("/{id_of_vacancies}", response_model=VacancyRead)
async def read_vacancy(id_of_vacancies: int, session: SessionDep, user: CurrentUser):
    vacancy = await service.get_vacancy(session, id_of_vacancies)
    hidden = user.role == UserRole.EMPLOYEE and vacancy and vacancy.status != "open"
    if vacancy is None or hidden:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Вакансия не найдена")
    return vacancy


@router.post("/", response_model=VacancyRead, status_code=status.HTTP_201_CREATED)
async def create_vacancy(data: VacancyCreate, session: SessionDep, user: HRUser):
    await check_department(session, data.department_id)
    skills = await load_skills(session, data.skill_ids)
    return await service.create_vacancy(session, data, user.id, skills)


@router.patch("/{id_of_vacancies}", response_model=VacancyRead)
async def update_vacancy(
    id_of_vacancies: int, data: VacancyUpdate, session: SessionDep, _: HRUser
):
    vacancy = await service.get_vacancy(session, id_of_vacancies)
    if vacancy is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Вакансия не найдена")
    if data.department_id is not None:
        await check_department(session, data.department_id)
    skills = None
    if data.skill_ids is not None:
        skills = await load_skills(session, data.skill_ids)
    return await service.update_vacancy(session, vacancy, data, skills)


@router.delete("/{id_of_vacancies}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_vacancy(id_of_vacancies: int, session: SessionDep, _: HRUser) -> None:
    vacancy = await service.get_vacancy(session, id_of_vacancies)
    if vacancy is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Вакансия не найдена")
    await service.delete_vacancy(session, vacancy)
