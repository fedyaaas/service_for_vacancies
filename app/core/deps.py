from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

from app.core.database import SessionDep
from app.core.security import decode_access_token
from app.models import User, UserRole
from app.services import user as user_service

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)], session: SessionDep
) -> User:
    id_of_users = decode_access_token(token)
    user = await user_service.get_user(session, id_of_users) if id_of_users else None
    if user is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Неверный или просроченный токен",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


ROLE_LEVEL = {UserRole.EMPLOYEE: 1, UserRole.HR: 2, UserRole.ADMIN: 3}


def require_role(minimal: UserRole):

    async def checker(user: CurrentUser) -> User:
        if ROLE_LEVEL[user.role] < ROLE_LEVEL[minimal]:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Недостаточно прав")
        return user

    return checker


AdminUser = Annotated[User, Depends(require_role(UserRole.ADMIN))]
HRUser = Annotated[User, Depends(require_role(UserRole.HR))]
