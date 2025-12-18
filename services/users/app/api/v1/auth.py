"""API endpoints для аутентификации"""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.core.security import (
    create_access_token,
    create_token_data,
    verify_password,
)
from app.schemas.auth import Token, UserLogin
from app.services.user_service import UserService
from shared.database.session import get_db

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

# OAuth2 схема для получения токена из заголовка
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


def get_user_service(db: Session = Depends(get_db)) -> UserService:
    """Dependency для получения UserService"""
    return UserService(db)


@router.post("/login", response_model=Token)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    service: UserService = Depends(get_user_service),
):
    """
    Вход пользователя и получение JWT токена.

    Использование:
    - email: email пользователя
    - password: пароль
    """
    # Получаем пользователя по email
    user_data = service.get_user_by_email(
        form_data.username
    )  # OAuth2 использует username для email

    if not user_data:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Проверяем пароль
    if not verify_password(form_data.password, user_data["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Проверяем, активен ли пользователь
    if not user_data["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is inactive",
        )

    # Создаем токен
    token_data = create_token_data(
        user_id=user_data["id"],
        email=user_data["email"],
        role=user_data["role"],
    )
    access_token = create_access_token(data=token_data)

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": 30 * 60,  # 30 минут в секундах
    }


@router.post("/login-json", response_model=Token)
async def login_json(
    login_data: UserLogin,
    service: UserService = Depends(get_user_service),
):
    """
    Вход пользователя через JSON (альтернатива OAuth2).

    Использование:
    - email: email пользователя
    - password: пароль
    """
    # Получаем пользователя по email
    user_data = service.get_user_by_email(login_data.email)

    if not user_data:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )

    # Проверяем пароль
    if not verify_password(login_data.password, user_data["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )

    # Проверяем, активен ли пользователь
    if not user_data["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is inactive",
        )

    # Создаем токен
    token_data = create_token_data(
        user_id=user_data["id"],
        email=user_data["email"],
        role=user_data["role"],
    )
    access_token = create_access_token(data=token_data)

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": 30 * 60,  # 30 минут в секундах
    }
