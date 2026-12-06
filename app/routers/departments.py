from fastapi import APIRouter, HTTPException, status
from sqlalchemy.exc import IntegrityError

from app.core.database import SessionDep
from app.core.deps import AdminUser
from app.schemas.department import DepartmentCreate, DepartmentRead
from app.services import department as service

router = APIRouter(prefix="/departments", tags=["Отделы"])


@router.get("/", response_model=list[DepartmentRead])
async def list_departments(session: SessionDep):
    return await service.get_departments(session)


@router.get("/{id_of_departments}", response_model=DepartmentRead)
async def read_department(id_of_departments: int, session: SessionDep):
    department = await service.get_department(session, id_of_departments)
    if department is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Отдел не найден")
    return department


@router.post("/", response_model=DepartmentRead, status_code=status.HTTP_201_CREATED)
async def create_department(data: DepartmentCreate, session: SessionDep, _: AdminUser):
    if await service.get_department_by_name(session, data.name):
        raise HTTPException(status.HTTP_409_CONFLICT, "Такой отдел уже есть")
    return await service.create_department(session, data)


@router.put("/{id_of_departments}", response_model=DepartmentRead)
async def update_department(
    id_of_departments: int, data: DepartmentCreate, session: SessionDep, _: AdminUser
):
    department = await service.get_department(session, id_of_departments)
    if department is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Отдел не найден")
    existing = await service.get_department_by_name(session, data.name)
    if existing and existing.id != id_of_departments:
        raise HTTPException(status.HTTP_409_CONFLICT, "Такой отдел уже есть")
    return await service.update_department(session, department, data)


@router.delete("/{id_of_departments}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_department(
    id_of_departments: int, session: SessionDep, _: AdminUser
) -> None:
    department = await service.get_department(session, id_of_departments)
    if department is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Отдел не найден")
    try:
        await service.delete_department(session, department)
    except IntegrityError:
        await session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "В отделе есть сотрудники или вакансии"
        )
