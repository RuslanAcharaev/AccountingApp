"""Pydantic схемы для бухгалтерского учета"""

from datetime import date, datetime
from decimal import Decimal
from typing import ClassVar, Optional
from uuid import UUID

from pydantic import Field

from shared.models.accounting import AccountType
from shared.models.base import BaseModel


class AccountBase(BaseModel):
    """Базовая схема счета"""

    number: str = Field(..., min_length=1, max_length=20, description="Номер счета")
    name: str = Field(..., min_length=1, max_length=255, description="Название счета")
    type: AccountType = Field(..., description="Тип счета")
    parent_account_id: Optional[UUID] = Field(
        default=None, description="ID родительского счета"
    )


class AccountCreate(AccountBase):
    """Схема для создания счета"""

    company_id: UUID = Field(..., description="ID компании")


class AccountUpdate(BaseModel):
    """Схема для обновления счета"""

    number: Optional[str] = Field(default=None, min_length=1, max_length=20)
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    type: Optional[AccountType] = None
    parent_account_id: Optional[UUID] = None
    is_active: Optional[bool] = None


class AccountResponse(AccountBase):
    """Схема ответа c данными счета"""

    id: UUID
    company_id: UUID
    balance: Decimal
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config: ClassVar[dict] = {"from_attributes": True}


class TransactionBase(BaseModel):
    """Базовая схема проводки"""

    transaction_date: date = Field(..., description="Дата проводки")
    debit_account_id: UUID = Field(..., description="ID счета дебета")
    credit_account_id: UUID = Field(..., description="ID счета кредита")
    amount: Decimal = Field(..., gt=0, description="Сумма проводки")
    description: str = Field(
        ..., min_length=1, max_length=1000, description="Описание проводки"
    )
    document_id: Optional[UUID] = Field(
        default=None, description="ID связанного документа"
    )


class TransactionCreate(TransactionBase):
    """Схема для создания проводки"""

    company_id: UUID = Field(..., description="ID компании")


class TransactionResponse(TransactionBase):
    """Схема ответа c данными проводки"""

    id: UUID
    company_id: UUID
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config: ClassVar[dict] = {"from_attributes": True}
