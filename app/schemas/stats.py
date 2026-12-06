from pydantic import BaseModel

from app.models import ApplicationStatus, VacancyStatus


class VacancyApplicationsCount(BaseModel):
    vacancy_id: int
    title: str
    applications_count: int


class StatsRead(BaseModel):
    users_total: int
    vacancies_by_status: dict[VacancyStatus, int]
    applications_by_status: dict[ApplicationStatus, int]
    top_vacancies: list[VacancyApplicationsCount]
