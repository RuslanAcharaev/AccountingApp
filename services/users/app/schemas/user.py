"""Pydantic схемы для пользователей и компаний"""

from datetime import datetime
from typing import ClassVar, Optional
from uuid import UUID

from pydantic import EmailStr, Field

from shared.models.base import BaseModel
from shared.models.user import UserRole


class CompanyBase(BaseModel):
    """Базовая схема компании"""

    name: str = Field(
        ..., min_length=1, max_length=255, description="Название компании"
    )
    tax_system: str = Field(..., max_length=100, description="Система налогообложения")
    inn: Optional[str] = Field(default=None, max_length=12, description="ИНН")
    director_name: Optional[str] = Field(
        default=None, max_length=255, description="ФИО директора"
    )
    legal_address: Optional[str] = Field(default=None, description="Юридический адрес")


class CompanyCreate(CompanyBase):
    """Схема для создания компании"""

    pass


class CompanyUpdate(BaseModel):
    """Схема для обновления компании"""

    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    tax_system: Optional[str] = Field(default=None, max_length=100)
    inn: Optional[str] = Field(default=None, max_length=12)
    director_name: Optional[str] = Field(default=None, max_length=255)
    legal_address: Optional[str] = Field(default=None)
    is_active: Optional[bool] = None


class CompanyResponse(CompanyBase):
    """Схема ответа c данными компании"""

    id: UUID
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config: ClassVar[dict] = {"from_attributes": True}


class UserBase(BaseModel):
    """Базовая схема пользователя"""

    email: EmailStr = Field(..., description="Email пользователя")
    full_name: Optional[str] = Field(
        default=None, max_length=255, description="Полное имя"
    )
    role: UserRole = Field(default=UserRole.ACCOUNTANT, description="Роль пользователя")


class UserCreate(UserBase):
    """Схема для создания пользователя"""

    company_id: UUID = Field(..., description="ID компании")
    password: str = Field(..., min_length=8, description="Пароль")


class UserUpdate(BaseModel):
    """Схема для обновления пользователя"""

    email: Optional[EmailStr] = None
    full_name: Optional[str] = Field(default=None, max_length=255)
    role: Optional[UserRole] = None
    password: Optional[str] = Field(default=None, min_length=8)
    is_active: Optional[bool] = None


class UserResponse(UserBase):
    """Схема ответа c данными пользователя"""

    id: UUID
    company_id: UUID
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config: ClassVar[dict] = {"from_attributes": True}
