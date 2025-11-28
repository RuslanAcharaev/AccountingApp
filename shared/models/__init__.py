"""Общие Pydantic модели для всех сервисов"""

from shared.models.accounting import Account, AccountType, Transaction
from shared.models.base import BaseModel
from shared.models.document import Document, DocumentStatus, DocumentType
from shared.models.events import (
    BaseEvent,
    CompanyCreatedEvent,
    CompanyDeletedEvent,
    CompanyUpdatedEvent,
    EventType,
    UserCreatedEvent,
    UserDeletedEvent,
    UserUpdatedEvent,
)
from shared.models.user import Company, User, UserRole

__all__ = [
    "BaseModel",
    "Company",
    "User",
    "UserRole",
    "Account",
    "Transaction",
    "AccountType",
    "Document",
    "DocumentType",
    "DocumentStatus",
    "BaseEvent",
    "EventType",
    "CompanyCreatedEvent",
    "CompanyUpdatedEvent",
    "CompanyDeletedEvent",
    "UserCreatedEvent",
    "UserUpdatedEvent",
    "UserDeletedEvent",
]
