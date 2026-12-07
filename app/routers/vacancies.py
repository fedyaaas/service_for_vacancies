from fastapi import APIRouter, HTTPException, Query, Request, Response, status

from app.core.database import SessionDep
from app.core.deps import CurrentUser, HRUser
from app.core.pagination import PaginationDep, set_page_headers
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
    unique_ids: list[int] = []
    seen: set[int] = set()
    for id_of_skills in ids_of_skills:
        if id_of_skills not in seen:
            seen.add(id_of_skills)
            unique_ids.append(id_of_skills)
    found = {
        skill.id: skill
        for skill in await skill_service.get_skills_by_ids(session, unique_ids)
    }
    missing = [id_of_skills for id_of_skills in unique_ids if id_of_skills not in found]
    if missing:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Навыки не найдены: {missing}")
    return [found[id_of_skills] for id_of_skills in unique_ids]


@router.get("/", response_model=list[VacancyRead])
async def list_vacancies(
    session: SessionDep,
    user: CurrentUser,
    page: PaginationDep,
    request: Request,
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
    set_page_headers(request, response, page, total)
    return vacancies


@router.get("/{id_of_vacancies}", response_model=VacancyRead)
async def read_vacancy(id_of_vacancies: int, session: SessionDep, user: CurrentUser):
    vacancy = await service.get_vacancy(session, id_of_vacancies)
    if vacancy is None or not await service.can_view(session, user, vacancy):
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
    if data.status is not None and not service.can_change_status(
        vacancy.status, data.status
    ):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Нельзя перевести вакансию из «{vacancy.status}» в «{data.status}»",
        )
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
