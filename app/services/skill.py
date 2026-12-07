from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Skill
from app.schemas.skill import SkillCreate


async def get_skills(session: AsyncSession) -> list[Skill]:
    result = await session.scalars(select(Skill).order_by(Skill.name))
    return list(result)


async def get_skill(session: AsyncSession, id_of_skills: int) -> Skill | None:
    return await session.get(Skill, id_of_skills)


async def get_skill_by_name(session: AsyncSession, name: str) -> Skill | None:
    return await session.scalar(
        select(Skill).where(func.lower(Skill.name) == name.lower())
    )


async def create_skill(session: AsyncSession, data: SkillCreate) -> Skill:
    skill = Skill(name=data.name)
    session.add(skill)
    await session.commit()
    await session.refresh(skill)
    return skill


async def update_skill(session: AsyncSession, skill: Skill, data: SkillCreate) -> Skill:
    skill.name = data.name
    await session.commit()
    await session.refresh(skill)
    return skill


async def delete_skill(session: AsyncSession, skill: Skill) -> None:
    await session.delete(skill)
    await session.commit()


async def get_skills_by_ids(session: AsyncSession, ids: list[int]) -> list[Skill]:
    if not ids:
        return []
    result = await session.scalars(select(Skill).where(Skill.id.in_(ids)))
    return list(result)
