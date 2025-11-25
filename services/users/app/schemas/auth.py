"""Pydantic схемы для аутентификации"""

from typing import Optional

from pydantic import EmailStr, Field

from shared.models.base import BaseModel


class UserLogin(BaseModel):
    """Схема для входа пользователя"""

    email: EmailStr = Field(..., description="Email пользователя")
    password: str = Field(..., min_length=8, description="Пароль")


class Token(BaseModel):
    """Схема токена доступа"""

    access_token: str = Field(..., description="JWT токен доступа")
    token_type: str = Field(default="bearer", description="Тип токена")
    expires_in: int = Field(..., description="Время жизни токена в секундах")


class TokenData(BaseModel):
    """Данные из токена"""

    user_id: Optional[str] = None
    email: Optional[str] = None
    role: Optional[str] = None
