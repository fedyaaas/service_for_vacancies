from fastapi import APIRouter, HTTPException, Response, status

from app.core.database import SessionDep
from app.core.deps import CurrentUser, HRUser
from app.core.pagination import PaginationDep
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
FINAL_STATUSES = {ApplicationStatus.ACCEPTED, ApplicationStatus.REJECTED}


@router.post("/", response_model=ApplicationRead, status_code=status.HTTP_201_CREATED)
async def apply(
    data: ApplicationCreate, session: SessionDep, user: CurrentUser, redis: RedisDep
):
    """Отклик на открытую вакансию"""
    vacancy = await vacancy_service.get_vacancy(session, data.vacancy_id)
    if vacancy is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Вакансия не найдена")
    if vacancy.status != VacancyStatus.OPEN:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Вакансия не принимает отклики"
        )
    if await service.get_user_application(session, data.vacancy_id, user.id):
        raise HTTPException(status.HTTP_409_CONFLICT, "Вы уже откликнулись на вакансию")
    application = await service.create_application(session, data, user.id)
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
    session: SessionDep, user: CurrentUser, page: PaginationDep, response: Response
):
    """Мои отклики"""
    applications, total = await service.get_applications(session, page, user_id=user.id)
    response.headers["X-Total-Count"] = str(total)
    return applications


@router.get("/", response_model=list[ApplicationRead])
async def list_applications(
    session: SessionDep,
    _: HRUser,
    page: PaginationDep,
    response: Response,
    vacancy_id: int | None = None,
):
    """Все отклики с фильтром по вакансии, только для HR и админа"""
    applications, total = await service.get_applications(
        session, page, vacancy_id=vacancy_id
    )
    response.headers["X-Total-Count"] = str(total)
    return applications


@router.patch("/{application_id}/status", response_model=ApplicationRead)
async def change_status(
    application_id: int,
    data: ApplicationStatusUpdate,
    session: SessionDep,
    _: HRUser,
    redis: RedisDep,
):
    """Смена статуса отклика, только для HR и админа"""
    application = await service.get_application(session, application_id)
    if application is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Отклик не найден")
    if application.status in FINAL_STATUSES:
        raise HTTPException(status.HTTP_409_CONFLICT, "Отклик уже рассмотрен")
    if data.status == ApplicationStatus.SUBMITTED:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Нельзя вернуть статус «подан»"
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


@router.delete("/{application_id}", status_code=status.HTTP_204_NO_CONTENT)
async def withdraw(application_id: int, session: SessionDep, user: CurrentUser) -> None:
    """Отзыв своего отклика, пока он не взят в работу"""
    application = await service.get_application(session, application_id)
    if application is None or application.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Отклик не найден")
    if application.status != ApplicationStatus.SUBMITTED:
        raise HTTPException(status.HTTP_409_CONFLICT, "Отклик уже взят в работу")
    await service.delete_application(session, application)
