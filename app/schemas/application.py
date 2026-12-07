from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models import ApplicationStatus
from app.schemas.validators import clean_cover_letter


class ApplicationCreate(BaseModel):
    vacancy_id: int
    cover_letter: str | None = Field(default=None, max_length=2000)

    @field_validator("cover_letter")
    @classmethod
    def validate_cover_letter(cls, value: str | None) -> str | None:
        return clean_cover_letter(value)


class ApplicationStatusUpdate(BaseModel):
    status: ApplicationStatus


class ApplicationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    vacancy_id: int
    user_id: int
    cover_letter: str | None
    status: ApplicationStatus
    created_at: datetime
