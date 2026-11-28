import enum
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models import VacancyStatus
from app.schemas.skill import SkillRead


class VacancySort(enum.StrEnum):
    """Варианты сортировки списка вакансий"""

    NEWEST = "newest"
    OLDEST = "oldest"
    TITLE = "title"


class VacancyCreate(BaseModel):
    """Данные для создания вакансии"""

    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=10)
    department_id: int
    skill_ids: list[int] = []


class VacancyUpdate(BaseModel):
    """Данные для изменения вакансии, все поля необязательные"""

    title: str | None = Field(default=None, min_length=3, max_length=200)
    description: str | None = Field(default=None, min_length=10)
    status: VacancyStatus | None = None
    department_id: int | None = None
    skill_ids: list[int] | None = None


class VacancyRead(BaseModel):
    """Вакансия в ответе API"""

    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    description: str
    status: VacancyStatus
    department_id: int
    created_by_id: int
    created_at: datetime
    skills: list[SkillRead]
