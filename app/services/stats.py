from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Application, ApplicationStatus, User, Vacancy, VacancyStatus
from app.schemas.stats import StatsRead, VacancyApplicationsCount


async def get_stats(session: AsyncSession, top: int = 5) -> StatsRead:
    """Считает пользователей, вакансии и отклики по статусам и топ вакансий"""
    users_total = await session.scalar(select(func.count()).select_from(User))
    vacancy_rows = await session.execute(
        select(Vacancy.status, func.count()).group_by(Vacancy.status)
    )
    application_rows = await session.execute(
        select(Application.status, func.count()).group_by(Application.status)
    )
    # статусы без записей тоже попадают в ответ с нулем
    vacancies = {status: 0 for status in VacancyStatus}
    vacancies.update(dict(vacancy_rows.all()))
    applications = {status: 0 for status in ApplicationStatus}
    applications.update(dict(application_rows.all()))
    count = func.count(Application.id)
    top_rows = await session.execute(
        select(Vacancy.id, Vacancy.title, count)
        .join(Application, Application.vacancy_id == Vacancy.id)
        .group_by(Vacancy.id)
        .order_by(count.desc(), Vacancy.id)
        .limit(top)
    )
    return StatsRead(
        users_total=users_total,
        vacancies_by_status=vacancies,
        applications_by_status=applications,
        top_vacancies=[
            VacancyApplicationsCount(
                vacancy_id=row[0], title=row[1], applications_count=row[2]
            )
            for row in top_rows.all()
        ],
    )
