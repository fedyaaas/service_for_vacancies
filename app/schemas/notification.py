import enum
from datetime import datetime

from pydantic import BaseModel


class NotificationType(enum.StrEnum):
    NEW_APPLICATION = "new_application"
    STATUS_CHANGED = "status_changed"


class NotificationRead(BaseModel):
    type: NotificationType
    text: str
    vacancy_id: int
    application_id: int
    created_at: datetime
