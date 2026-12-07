from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password, verify_password
from app.models import User, UserRole
from app.schemas.user import UserCreate

DUMMY_HASH = hash_password("timing-attack-protection")


async def get_users(session: AsyncSession) -> list[User]:
    result = await session.scalars(select(User).order_by(User.id))
    return list(result)


async def get_user(session: AsyncSession, id_of_users: int) -> User | None:
    return await session.get(User, id_of_users)


async def get_user_by_email(session: AsyncSession, email: str) -> User | None:
    return await session.scalar(select(User).where(User.email == email.lower()))


async def create_user(session: AsyncSession, data: UserCreate) -> User:
    user = User(
        email=data.email.lower(),
        hashed_password=hash_password(data.password),
        full_name=data.full_name,
        department_id=data.department_id,
        role=UserRole.EMPLOYEE,
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return user


async def authenticate(session: AsyncSession, email: str, password: str) -> User | None:
    user = await get_user_by_email(session, email)
    # хеш проверяется и для несуществующего email, чтобы по времени ответа
    # нельзя было узнать, зарегистрирован ли адрес
    hashed = user.hashed_password if user is not None else DUMMY_HASH
    password_ok = verify_password(password, hashed)
    if user is None or not password_ok:
        return None
    return user


async def set_role(session: AsyncSession, user: User, role: UserRole) -> User:
    user.role = role
    await session.commit()
    await session.refresh(user)
    return user


async def ensure_admin(
    session: AsyncSession, email: str, password: str, full_name: str
) -> User | None:
    if await get_user_by_email(session, email):
        return None
    admin = User(
        email=email.lower(),
        hashed_password=hash_password(password),
        full_name=full_name,
        role=UserRole.ADMIN,
    )
    session.add(admin)
    await session.commit()
    await session.refresh(admin)
    return admin
