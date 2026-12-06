from fastapi import APIRouter, HTTPException, status

from app.core.database import SessionDep
from app.core.deps import AdminUser
from app.schemas.skill import SkillCreate, SkillRead
from app.services import skill as service

router = APIRouter(prefix="/skills", tags=["Навыки"])


@router.get("/", response_model=list[SkillRead])
async def list_skills(session: SessionDep):
    return await service.get_skills(session)


@router.get("/{id_of_skills}", response_model=SkillRead)
async def read_skill(id_of_skills: int, session: SessionDep):
    skill = await service.get_skill(session, id_of_skills)
    if skill is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Навык не найден")
    return skill


@router.post("/", response_model=SkillRead, status_code=status.HTTP_201_CREATED)
async def create_skill(data: SkillCreate, session: SessionDep, _: AdminUser):
    if await service.get_skill_by_name(session, data.name):
        raise HTTPException(status.HTTP_409_CONFLICT, "Такой навык уже есть")
    return await service.create_skill(session, data)


@router.put("/{id_of_skills}", response_model=SkillRead)
async def update_skill(
    id_of_skills: int, data: SkillCreate, session: SessionDep, _: AdminUser
):
    skill = await service.get_skill(session, id_of_skills)
    if skill is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Навык не найден")
    existing = await service.get_skill_by_name(session, data.name)
    if existing and existing.id != id_of_skills:
        raise HTTPException(status.HTTP_409_CONFLICT, "Такой навык уже есть")
    return await service.update_skill(session, skill, data)


@router.delete("/{id_of_skills}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_skill(id_of_skills: int, session: SessionDep, _: AdminUser) -> None:
    skill = await service.get_skill(session, id_of_skills)
    if skill is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Навык не найден")
    await service.delete_skill(session, skill)
