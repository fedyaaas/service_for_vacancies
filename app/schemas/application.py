from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models import ApplicationStatus


class ApplicationCreate(BaseModel):
    """Данные для отклика на вакансию"""

    vacancy_id: int
    cover_letter: str | None = Field(default=None, max_length=2000)


class ApplicationStatusUpdate(BaseModel):
    """Новый статус отклика"""

    status: ApplicationStatus


class ApplicationRead(BaseModel):
    """Отклик в ответе API"""

    model_config = ConfigDict(from_attributes=True)
    id: int
    vacancy_id: int
    user_id: int
    cover_letter: str | None
    status: ApplicationStatus
    created_at: datetime
