"""Pydantic схемы для документов"""

from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.document import DocumentStatus, DocumentType


class DocumentBase(BaseModel):
    """Базовая схема документа"""

    document_type: DocumentType = Field(
        ...,
        description="Тип документа",
    )
    document_number: str = Field(
        ...,
        min_length=1,
        max_length=50,
        description="Номер документа",
    )
    document_date: date = Field(
        ...,
        description="Дата документа",
    )
    counterparty_id: Optional[UUID] = Field(
        None,
        description="ID контрагента",
    )
    counterparty_name: Optional[str] = Field(
        None,
        max_length=255,
        description="Наименование контрагента",
    )
    amount: Optional[Decimal] = Field(
        None,
        ge=0,
        description="Сумма документа",
    )
    currency: str = Field(
        "RUB",
        min_length=3,
        max_length=3,
        description="Валюта (ISO 4217)",
    )
    vat_amount: Optional[Decimal] = Field(
        None,
        ge=0,
        description="Сумма НДС",
    )
    description: Optional[str] = Field(
        None,
        description="Описание документа",
    )
    notes: Optional[str] = Field(
        None,
        description="Примечания",
    )
    is_incoming: bool = Field(
        True,
        description="Входящий документ (True) или исходящий (False)",
    )

    @field_validator("currency")
    @classmethod
    def currency_uppercase(cls, v: str) -> str:
        return v.upper()


class DocumentCreate(DocumentBase):
    """Схема для создания документа"""

    company_id: UUID = Field(
        ...,
        description="ID компании",
    )
    status: DocumentStatus = Field(
        DocumentStatus.DRAFT,
        description="Статус документа",
    )
    created_by: Optional[UUID] = Field(
        None,
        description="ID пользователя-создателя",
    )


class DocumentUpdate(BaseModel):
    """Схема для обновления документа"""

    document_number: Optional[str] = Field(
        None,
        min_length=1,
        max_length=50,
    )
    document_date: Optional[date] = None
    counterparty_id: Optional[UUID] = None
    counterparty_name: Optional[str] = None
    amount: Optional[Decimal] = Field(None, ge=0)
    currency: Optional[str] = Field(None, min_length=3, max_length=3)
    vat_amount: Optional[Decimal] = Field(None, ge=0)
    description: Optional[str] = None
    notes: Optional[str] = None
    status: Optional[DocumentStatus] = None
    is_incoming: Optional[bool] = None

    @field_validator("currency")
    @classmethod
    def currency_uppercase(cls, v: Optional[str]) -> Optional[str]:
        return v.upper() if v else None

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "document_number": "INV-2024-001",
                "amount": "15000.00",
                "status": "approved",
            }
        }
    )


class DocumentResponse(BaseModel):
    """Схема ответа c документом"""

    id: UUID
    company_id: UUID
    document_type: DocumentType
    document_number: str
    document_date: date
    counterparty_id: Optional[UUID] = None
    counterparty_name: Optional[str] = None
    amount: Optional[Decimal] = None
    currency: str
    vat_amount: Optional[Decimal] = None
    description: Optional[str] = None
    notes: Optional[str] = None
    status: DocumentStatus
    is_incoming: bool
    journal_entry_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    created_by: Optional[UUID] = None

    model_config = ConfigDict(from_attributes=True)


class DocumentListResponse(BaseModel):
    """Схема для списка документов c пагинацией"""

    items: list[DocumentResponse]
    total: int
    skip: int
    limit: int


class DocumentFilter(BaseModel):
    """Фильтры для списка документов"""

    document_type: Optional[DocumentType] = None
    status: Optional[DocumentStatus] = None
    counterparty_id: Optional[UUID] = None
    date_from: Optional[date] = None
    date_to: Optional[date] = None
    is_incoming: Optional[bool] = None
    min_amount: Optional[Decimal] = None
    max_amount: Optional[Decimal] = None
