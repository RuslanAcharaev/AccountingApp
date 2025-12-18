"""Pydantic схемы для платежей"""

from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.payment import PaymentMethod, PaymentStatus, PaymentType


class PaymentBase(BaseModel):
    """Базовая схема платежа"""

    payment_type: PaymentType = Field(
        ...,
        description="Тип платежа",
    )
    payment_number: str = Field(
        ...,
        min_length=1,
        max_length=50,
        description="Номер платежа",
    )
    payment_date: date = Field(
        ...,
        description="Дата платежа",
    )
    amount: Decimal = Field(
        ...,
        gt=0,
        description="Сумма платежа",
    )
    currency: str = Field(
        "RUB",
        min_length=3,
        max_length=3,
        description="Валюта (ISO 4217)",
    )
    payment_method: PaymentMethod = Field(
        PaymentMethod.BANK_TRANSFER,
        description="Способ оплаты",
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
    bank_account: Optional[str] = Field(
        None,
        max_length=50,
        description="Номер банковского счёта",
    )
    bank_name: Optional[str] = Field(
        None,
        max_length=255,
        description="Наименование банка",
    )
    description: Optional[str] = Field(
        None,
        description="Назначение платежа",
    )
    document_id: Optional[UUID] = Field(
        None,
        description="ID связанного документа",
    )

    @field_validator("currency")
    @classmethod
    def currency_uppercase(cls, v: str) -> str:
        return v.upper()


class PaymentCreate(PaymentBase):
    """Схема для создания платежа"""

    company_id: UUID = Field(
        ...,
        description="ID компании",
    )
    status: PaymentStatus = Field(
        PaymentStatus.PENDING,
        description="Статус платежа",
    )


class PaymentUpdate(BaseModel):
    """Схема для обновления платежа"""

    payment_number: Optional[str] = Field(
        None,
        min_length=1,
        max_length=50,
    )
    payment_date: Optional[date] = None
    amount: Optional[Decimal] = Field(None, gt=0)
    currency: Optional[str] = Field(None, min_length=3, max_length=3)
    payment_method: Optional[PaymentMethod] = None
    counterparty_id: Optional[UUID] = None
    counterparty_name: Optional[str] = None
    bank_account: Optional[str] = None
    bank_name: Optional[str] = None
    description: Optional[str] = None
    document_id: Optional[UUID] = None
    status: Optional[PaymentStatus] = None

    @field_validator("currency")
    @classmethod
    def currency_uppercase(cls, v: Optional[str]) -> Optional[str]:
        return v.upper() if v else None

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "payment_number": "PAY-2024-0001",
                "amount": "50000.00",
                "status": "completed",
            }
        }
    )


class PaymentResponse(BaseModel):
    """Схема ответа c платежом"""

    id: UUID
    company_id: UUID
    payment_type: PaymentType
    payment_number: str
    payment_date: date
    amount: Decimal
    currency: str
    payment_method: PaymentMethod
    counterparty_id: Optional[UUID] = None
    counterparty_name: Optional[str] = None
    bank_account: Optional[str] = None
    bank_name: Optional[str] = None
    description: Optional[str] = None
    document_id: Optional[UUID] = None
    transaction_id: Optional[UUID] = None
    status: PaymentStatus
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class PaymentListResponse(BaseModel):
    """Схема для списка платежей"""

    items: list[PaymentResponse]
    total: int
    skip: int
    limit: int
