from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.validators import collapse_spaces


class DepartmentCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)

    @field_validator("name", mode="before")
    @classmethod
    def validate_name(cls, value: object) -> object:
        return collapse_spaces(value) if isinstance(value, str) else value


class DepartmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
