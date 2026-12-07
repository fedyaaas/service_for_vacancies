from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Application, ApplicationStatus, User, Vacancy, VacancyStatus
from app.schemas.stats import StatsRead, VacancyApplicationsCount


def top_k(counts: dict[int, int], k: int) -> list[tuple[int, int]]:
    # держим отсортированный список из не более чем k лучших, вставляя
    # каждую вакансию на своё место: O(n·k) вместо сортировки всего за O(n log n)
    # порядок: больше откликов выше, при равенстве меньший id выше
    best: list[tuple[int, int]] = []
    for id_of_vacancies, count in counts.items():
        position = len(best)
        while position > 0 and (
            best[position - 1][1] < count
            or (
                best[position - 1][1] == count
                and best[position - 1][0] > id_of_vacancies
            )
        ):
            position -= 1
        if position < k:
            best.insert(position, (id_of_vacancies, count))
            if len(best) > k:
                best.pop()
    return best


async def get_stats(session: AsyncSession, top: int = 5) -> StatsRead:
    users_total = await session.scalar(select(func.count()).select_from(User))
    vacancies = {status: 0 for status in VacancyStatus}
    for status in await session.scalars(select(Vacancy.status)):
        vacancies[status] += 1
    applications = {status: 0 for status in ApplicationStatus}
    per_vacancy: dict[int, int] = {}
    rows = await session.execute(select(Application.status, Application.vacancy_id))
    for status, id_of_vacancies in rows:
        applications[status] += 1
        per_vacancy[id_of_vacancies] = per_vacancy.get(id_of_vacancies, 0) + 1
    leaders = top_k(per_vacancy, top)
    titles: dict[int, str] = {}
    if leaders:
        ids_of_vacancies = [id_of_vacancies for id_of_vacancies, _ in leaders]
        title_rows = await session.execute(
            select(Vacancy.id, Vacancy.title).where(Vacancy.id.in_(ids_of_vacancies))
        )
        for id_of_vacancies, title in title_rows:
            titles[id_of_vacancies] = title
    return StatsRead(
        users_total=users_total,
        vacancies_by_status=vacancies,
        applications_by_status=applications,
        top_vacancies=[
            VacancyApplicationsCount(
                vacancy_id=id_of_vacancies,
                title=titles[id_of_vacancies],
                applications_count=count,
            )
            for id_of_vacancies, count in leaders
        ],
    )
