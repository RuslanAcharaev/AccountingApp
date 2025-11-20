"""Модели бухгалтерского учета"""

from decimal import Decimal
from enum import Enum
from typing import Optional
from uuid import UUID

from pydantic import Field

from shared.models.base import BaseModel


class AccountType(str, Enum):
    """Типы счетов"""

    ASSET = "asset"  # Актив
    LIABILITY = "liability"  # Пассив
    EQUITY = "equity"  # Капитал
    REVENUE = "revenue"  # Доходы
    EXPENSE = "expense"  # Расходы


class Account(BaseModel):
    """Модель бухгалтерского счета"""

    company_id: UUID = Field(..., description="ID компании")
    number: str = Field(..., description="Номер счета", min_length=1, max_length=20)
    name: str = Field(..., description="Название счета", min_length=1, max_length=255)
    type: AccountType = Field(..., description="Тип счета")
    parent_account_id: Optional[UUID] = Field(
        default=None, description="ID родительского счета"
    )
    balance: Decimal = Field(default=Decimal("0.00"), description="Баланс счета")
    is_active: bool = Field(default=True, description="Активен ли счет")


class Transaction(BaseModel):
    """Модель бухгалтерской проводки"""

    company_id: UUID = Field(..., description="ID компании")
    date: str = Field(..., description="Дата проводки (ISO format)")
    debit_account_id: UUID = Field(..., description="ID счета дебета")
    credit_account_id: UUID = Field(..., description="ID счета кредита")
    amount: Decimal = Field(..., description="Сумма проводки", gt=0)
    description: str = Field(
        ..., description="Описание проводки", min_length=1, max_length=1000
    )
    document_id: Optional[UUID] = Field(
        default=None, description="ID связанного документа"
    )
