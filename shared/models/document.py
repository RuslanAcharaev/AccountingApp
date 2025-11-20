"""Модели документов"""

from enum import Enum
from typing import Optional
from uuid import UUID

from pydantic import Field

from shared.models.base import BaseModel


class DocumentType(str, Enum):
    """Типы документов"""

    INVOICE = "invoice"  # Счет-фактура
    CONTRACT = "contract"  # Договор
    ACT = "act"  # Акт
    PAYMENT_ORDER = "payment_order"  # Платежное поручение
    BANK_STATEMENT = "bank_statement"  # Банковская выписка
    OTHER = "other"  # Прочие


class DocumentStatus(str, Enum):
    """Статусы документов"""

    DRAFT = "draft"  # Черновик
    REGISTERED = "registered"  # Зарегистрирован
    PROCESSED = "processed"  # Обработан
    ARCHIVED = "archived"  # Архивирован


class Document(BaseModel):
    """Модель документа"""

    company_id: UUID = Field(..., description="ID компании")
    type: DocumentType = Field(..., description="Тип документа")
    number: Optional[str] = Field(
        default=None, description="Номер документа", max_length=100
    )
    date: str = Field(..., description="Дата документа (ISO format)")
    status: DocumentStatus = Field(
        default=DocumentStatus.DRAFT, description="Статус документа"
    )
    file_path: Optional[str] = Field(
        default=None, description="Путь к файлу", max_length=500
    )
    description: Optional[str] = Field(
        default=None, description="Описание документа", max_length=1000
    )
