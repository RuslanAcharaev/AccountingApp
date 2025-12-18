"""Модели пользователей и компаний"""

from enum import Enum
from typing import Optional
from uuid import UUID

from pydantic import EmailStr, Field

from shared.models.base import BaseModel


class UserRole(str, Enum):
    """Роли пользователей"""

    DIRECTOR = "director"  # Директор
    ACCOUNTANT = "accountant"  # Бухгалтер
    ADMIN = "admin"  # Администратор системы


class Company(BaseModel):
    """Модель компании"""

    name: str = Field(
        ..., description="Название компании", min_length=1, max_length=255
    )
    tax_system: str = Field(..., description="Система налогообложения")
    inn: Optional[str] = Field(default=None, description="ИНН", max_length=12)
    director_name: Optional[str] = Field(
        default=None, description="ФИО директора", max_length=255
    )
    legal_address: Optional[str] = Field(
        default=None, description="Юридический адрес", max_length=500
    )
    is_active: bool = Field(default=True, description="Активна ли компания")


class User(BaseModel):
    """Модель пользователя"""

    email: EmailStr = Field(..., description="Email пользователя")
    company_id: UUID = Field(..., description="ID компании")
    role: UserRole = Field(..., description="Роль пользователя")
    full_name: Optional[str] = Field(
        default=None, description="Полное имя", max_length=255
    )
    is_active: bool = Field(default=True, description="Активен ли пользователь")
    hashed_password: Optional[str] = Field(default=None, description="Хеш пароля")
