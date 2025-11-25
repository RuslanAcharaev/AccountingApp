"""API endpoints для управления пользователями"""

from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.middleware.auth import get_current_active_user
from app.schemas.user import UserCreate, UserResponse, UserUpdate
from app.services.user_service import UserService
from shared.database.session import get_db
from shared.utils.exceptions import NotFoundError, ValidationError
from shared.utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/api/v1/users", tags=["users"])


def get_user_service(db: Session = Depends(get_db)) -> UserService:
    """Dependency для получения UserService"""
    return UserService(db)


@router.post(
    "/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED
)
async def register_user(
    user_data: UserCreate,
    service: UserService = Depends(get_user_service),
):
    """Регистрация нового пользователя"""
    try:
        user = service.create_user(user_data)
        return user
    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=e.message
        ) from e


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(
    current_user: dict = Depends(get_current_active_user),
    service: UserService = Depends(get_user_service),
):
    """Получить информацию o текущем пользователе (требует аутентификации)"""
    user = service.get_user(current_user["id"])
    return user


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: UUID,
    service: UserService = Depends(get_user_service),
):
    """Получить пользователя по ID"""
    try:
        user = service.get_user(user_id)
        return user
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=e.message
        ) from e


@router.put("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: UUID,
    user_data: UserUpdate,
    service: UserService = Depends(get_user_service),
):
    """Обновить пользователя"""
    try:
        user = service.update_user(user_id, user_data)
        return user
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=e.message
        ) from e
    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=e.message
        ) from e


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: UUID,
    service: UserService = Depends(get_user_service),
):
    """Удалить пользователя"""
    try:
        service.delete_user(user_id)
        return None
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=e.message
        ) from e


@router.get("/company/{company_id}/users", response_model=List[UserResponse])
async def get_company_users(
    company_id: UUID,
    skip: int = 0,
    limit: int = 100,
    service: UserService = Depends(get_user_service),
    current_user: dict = Depends(get_current_active_user),
):
    """Получить всех пользователей компании (требует аутентификации)"""
    # Проверяем, что пользователь запрашивает пользователей своей компании
    if current_user["company_id"] != company_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: You can only view users from your company",
        )

    users = service.get_company_users(company_id, skip=skip, limit=limit)
    return users
