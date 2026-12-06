from fastapi import APIRouter, HTTPException, status

from app.core.database import SessionDep
from app.core.deps import AdminUser
from app.schemas.user import RoleUpdate, UserRead
from app.services import user as user_service

router = APIRouter(prefix="/users", tags=["Пользователи"])


@router.get("/", response_model=list[UserRead])
async def list_users(session: SessionDep, _: AdminUser):
    return await user_service.get_users(session)


@router.patch("/{id_of_users}/role", response_model=UserRead)
async def change_role(
    id_of_users: int, data: RoleUpdate, session: SessionDep, _: AdminUser
):
    user = await user_service.get_user(session, id_of_users)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Пользователь не найден")
    return await user_service.set_role(session, user, data.role)
