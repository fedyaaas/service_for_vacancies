import enum
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models import VacancyStatus
from app.schemas.skill import SkillRead
from app.schemas.validators import collapse_spaces


class VacancySort(enum.StrEnum):
    NEWEST = "newest"
    OLDEST = "oldest"
    TITLE = "title"


class VacancyCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=10)
    department_id: int
    skill_ids: list[int] = []

    @field_validator("title", mode="before")
    @classmethod
    def validate_title(cls, value: object) -> object:
        return collapse_spaces(value) if isinstance(value, str) else value


class VacancyUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=200)
    description: str | None = Field(default=None, min_length=10)
    status: VacancyStatus | None = None
    department_id: int | None = None
    skill_ids: list[int] | None = None

    @field_validator("title", mode="before")
    @classmethod
    def validate_title(cls, value: object) -> object:
        return collapse_spaces(value) if isinstance(value, str) else value

    @model_validator(mode="after")
    def check_not_empty(self) -> "VacancyUpdate":
        for field_name in type(self).model_fields:
            if getattr(self, field_name) is not None:
                return self
        raise ValueError("Передайте хотя бы одно поле для изменения")


class VacancyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    description: str
    status: VacancyStatus
    department_id: int
    created_by_id: int
    created_at: datetime
    skills: list[SkillRead]
