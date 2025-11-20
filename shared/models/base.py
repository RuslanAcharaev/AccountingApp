"""Базовые модели"""

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID, uuid4

from pydantic import BaseModel as PydanticBaseModel
from pydantic import ConfigDict, Field


class BaseModel(PydanticBaseModel):
    """Базовая модель c общими полями"""

    model_config = ConfigDict(
        from_attributes=True,
        validate_assignment=True,
        use_enum_values=True,
    )

    id: UUID = Field(default_factory=uuid4, description="Уникальный идентификатор")
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc), description="Дата создания"
    )
    updated_at: Optional[datetime] = Field(default=None, description="Дата обновления")
