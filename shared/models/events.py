"""Модели событий для Kafka"""

import uuid
from datetime import datetime
from enum import Enum
from uuid import UUID

from pydantic import Field

from shared.models.base import BaseModel


class EventType(str, Enum):
    """Типы событий"""

    # События компаний
    COMPANY_CREATED = "company.created"
    COMPANY_UPDATED = "company.updated"
    COMPANY_DELETED = "company.deleted"

    # События пользователей
    USER_CREATED = "user.created"
    USER_UPDATED = "user.updated"
    USER_DELETED = "user.deleted"


class BaseEvent(BaseModel):
    """Базовый класс для всех событий"""

    event_type: EventType = Field(..., description="Тип события")
    event_id: str = Field(
        default_factory=lambda: str(uuid.uuid4()), description="Уникальный ID события"
    )
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(), description="Время события"
    )
    source_service: str = Field(..., description="Сервис-источник события")


class CompanyCreatedEvent(BaseEvent):
    """Событие создания компании"""

    event_type: EventType = Field(
        default=EventType.COMPANY_CREATED, description="Тип события"
    )
    company_id: UUID = Field(..., description="ID компании")
    name: str = Field(..., description="Название компании")
    inn: str | None = Field(None, description="ИНН компании")
    tax_system: str = Field(..., description="Система налогообложения")


class CompanyUpdatedEvent(BaseEvent):
    """Событие обновления компании"""

    event_type: EventType = Field(
        default=EventType.COMPANY_UPDATED, description="Тип события"
    )
    company_id: UUID = Field(..., description="ID компании")
    name: str | None = Field(None, description="Название компании")
    inn: str | None = Field(None, description="ИНН компании")
    tax_system: str | None = Field(None, description="Система налогообложения")
    is_active: bool | None = Field(None, description="Активна ли компания")


class CompanyDeletedEvent(BaseEvent):
    """Событие удаления компании"""

    event_type: EventType = Field(
        default=EventType.COMPANY_DELETED, description="Тип события"
    )
    company_id: UUID = Field(..., description="ID компании")


class UserCreatedEvent(BaseEvent):
    """Событие создания пользователя"""

    event_type: EventType = Field(
        default=EventType.USER_CREATED, description="Тип события"
    )
    user_id: UUID = Field(..., description="ID пользователя")
    company_id: UUID = Field(..., description="ID компании")
    email: str = Field(..., description="Email пользователя")
    role: str = Field(..., description="Роль пользователя")


class UserUpdatedEvent(BaseEvent):
    """Событие обновления пользователя"""

    event_type: EventType = Field(
        default=EventType.USER_UPDATED, description="Тип события"
    )
    user_id: UUID = Field(..., description="ID пользователя")
    company_id: UUID | None = Field(None, description="ID компании")
    email: str | None = Field(None, description="Email пользователя")
    role: str | None = Field(None, description="Роль пользователя")
    is_active: bool | None = Field(None, description="Активен ли пользователь")


class UserDeletedEvent(BaseEvent):
    """Событие удаления пользователя"""

    event_type: EventType = Field(
        default=EventType.USER_DELETED, description="Тип события"
    )
    user_id: UUID = Field(..., description="ID пользователя")
    company_id: UUID = Field(..., description="ID компании")
