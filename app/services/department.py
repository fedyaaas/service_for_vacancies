from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Department
from app.schemas.department import DepartmentCreate


async def get_departments(session: AsyncSession) -> list[Department]:
    result = await session.scalars(select(Department).order_by(Department.id))
    return list(result)


async def get_department(
    session: AsyncSession, id_of_departments: int
) -> Department | None:
    return await session.get(Department, id_of_departments)


async def get_department_by_name(session: AsyncSession, name: str) -> Department | None:
    return await session.scalar(
        select(Department).where(func.lower(Department.name) == name.lower())
    )


async def create_department(
    session: AsyncSession, data: DepartmentCreate
) -> Department:
    department = Department(name=data.name)
    session.add(department)
    await session.commit()
    await session.refresh(department)
    return department


async def update_department(
    session: AsyncSession, department: Department, data: DepartmentCreate
) -> Department:
    department.name = data.name
    await session.commit()
    await session.refresh(department)
    return department


async def delete_department(session: AsyncSession, department: Department) -> None:
    await session.delete(department)
    await session.commit()
