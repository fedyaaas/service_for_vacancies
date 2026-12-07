from fastapi import APIRouter, HTTPException, Request, Response, status
from sqlalchemy.exc import IntegrityError

from app.core.database import SessionDep
from app.core.deps import CurrentUser, HRUser
from app.core.pagination import PaginationDep, set_page_headers
from app.core.redis import RedisDep
from app.models import ApplicationStatus, VacancyStatus
from app.schemas.application import (
    ApplicationCreate,
    ApplicationRead,
    ApplicationStatusUpdate,
)
from app.schemas.notification import NotificationType
from app.services import application as service
from app.services import notification as notification_service
from app.services import vacancy as vacancy_service

router = APIRouter(prefix="/applications", tags=["Отклики"])


@router.post("/", response_model=ApplicationRead, status_code=status.HTTP_201_CREATED)
async def apply(
    data: ApplicationCreate, session: SessionDep, user: CurrentUser, redis: RedisDep
):
    vacancy = await vacancy_service.get_vacancy(session, data.vacancy_id)
    if vacancy is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Вакансия не найдена")
    if vacancy.status != VacancyStatus.OPEN:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Вакансия не принимает отклики"
        )
    if await service.get_user_application(session, data.vacancy_id, user.id):
        raise HTTPException(status.HTTP_409_CONFLICT, "Вы уже откликнулись на вакансию")
    try:
        application = await service.create_application(session, data, user.id)
    except IntegrityError:
        # два одновременных запроса: оба прошли проверку выше,
        # второй упирается в уникальный ключ (vacancy_id, user_id)
        await session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Вы уже откликнулись на вакансию"
        ) from None
    await notification_service.notify(
        redis,
        vacancy.created_by_id,
        NotificationType.NEW_APPLICATION,
        f"Новый отклик на вакансию «{vacancy.title}»",
        vacancy.id,
        application.id,
    )
    return application


@router.get("/my", response_model=list[ApplicationRead])
async def my_applications(
    session: SessionDep,
    user: CurrentUser,
    page: PaginationDep,
    request: Request,
    response: Response,
):
    applications, total = await service.get_applications(
        session, page, id_of_users=user.id
    )
    set_page_headers(request, response, page, total)
    return applications


@router.get("/", response_model=list[ApplicationRead])
async def list_applications(
    session: SessionDep,
    _: HRUser,
    page: PaginationDep,
    request: Request,
    response: Response,
    id_of_vacancies: int | None = None,
):
    applications, total = await service.get_applications(
        session, page, id_of_vacancies=id_of_vacancies
    )
    set_page_headers(request, response, page, total)
    return applications


@router.patch("/{id_of_applications}/status", response_model=ApplicationRead)
async def change_status(
    id_of_applications: int,
    data: ApplicationStatusUpdate,
    session: SessionDep,
    _: HRUser,
    redis: RedisDep,
):
    application = await service.get_application(session, id_of_applications)
    if application is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Отклик не найден")
    if application.status in service.FINAL_STATUSES:
        raise HTTPException(status.HTTP_409_CONFLICT, "Отклик уже рассмотрен")
    if data.status == ApplicationStatus.SUBMITTED:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Нельзя вернуть статус «подан»"
        )
    if not service.can_change_status(application.status, data.status):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Нельзя перевести отклик из «{application.status}» в «{data.status}»",
        )
    updated = await service.set_status(session, application, data.status)
    vacancy = await vacancy_service.get_vacancy(session, updated.vacancy_id)
    status_text = notification_service.STATUS_TEXT[updated.status]
    await notification_service.notify(
        redis,
        updated.user_id,
        NotificationType.STATUS_CHANGED,
        f"Статус вашего отклика на вакансию «{vacancy.title}» изменен на «{status_text}»",
        updated.vacancy_id,
        updated.id,
    )
    return updated


@router.delete("/{id_of_applications}", status_code=status.HTTP_204_NO_CONTENT)
async def withdraw(
    id_of_applications: int, session: SessionDep, user: CurrentUser
) -> None:
    application = await service.get_application(session, id_of_applications)
    if application is None or application.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Отклик не найден")
    if application.status != ApplicationStatus.SUBMITTED:
        raise HTTPException(status.HTTP_409_CONFLICT, "Отклик уже взят в работу")
    await service.delete_application(session, application)
