"""Сервис для работы c пользователями"""

from typing import Optional
from uuid import UUID

from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from app.repositories.user_repository import UserRepository
from app.schemas.user import UserCreate, UserUpdate
from shared.utils.exceptions import ValidationError

# Контекст для хеширования паролей
pwd_context = PasswordHash.recommended()


class UserService:
    """Сервис для бизнес-логики работы c пользователями"""

    def __init__(self, db: Session):
        self.repository = UserRepository(db)

    @staticmethod
    def hash_password(password: str) -> str:
        """Хешировать пароль"""
        return pwd_context.hash(password)

    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        """Проверить пароль"""
        return pwd_context.verify(plain_password, hashed_password)

    def create_user(self, user_data: UserCreate) -> dict:
        """Создать нового пользователя"""
        # Проверяем, не существует ли уже пользователь c таким email
        existing_user = self.repository.get_by_email(user_data.email)
        if existing_user:
            raise ValidationError("User with this email already exists", field="email")

        # Хешируем пароль
        hashed_password = self.hash_password(user_data.password)

        # Создаем пользователя
        user = self.repository.create(
            email=user_data.email,
            company_id=user_data.company_id,
            hashed_password=hashed_password,
            role=user_data.role,
            full_name=user_data.full_name,
        )

        return {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
            "company_id": user.company_id,
            "is_active": user.is_active,
            "created_at": user.created_at,
        }

    def get_user(self, user_id: UUID) -> dict:
        """Получить пользователя по ID"""
        user = self.repository.get_by_id(user_id)
        if not user:
            from shared.utils.exceptions import NotFoundError

            raise NotFoundError("User", str(user_id))

        return {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
            "company_id": user.company_id,
            "is_active": user.is_active,
            "created_at": user.created_at,
            "updated_at": user.updated_at,
        }

    def get_user_by_email(self, email: str) -> Optional[dict]:
        """Получить пользователя по email"""
        user = self.repository.get_by_email(email)
        if not user:
            return None

        return {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
            "company_id": user.company_id,
            "is_active": user.is_active,
            "hashed_password": user.hashed_password,  # Для проверки пароля
        }

    def update_user(self, user_id: UUID, user_data: UserUpdate) -> dict:
        """Обновить пользователя"""
        update_data = user_data.model_dump(exclude_unset=True)

        # Если обновляется пароль, хешируем ero
        if "password" in update_data:
            update_data["hashed_password"] = self.hash_password(
                update_data.pop("password")
            )

        # Если обновляется email, проверяем уникальность
        if "email" in update_data:
            existing_user = self.repository.get_by_email(update_data["email"])
            if existing_user and existing_user.id != user_id:
                raise ValidationError(
                    "User with this email already exists", field="email"
                )

        user = self.repository.update(user_id, **update_data)

        return {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
            "company_id": user.company_id,
            "is_active": user.is_active,
            "updated_at": user.updated_at,
        }

    def delete_user(self, user_id: UUID) -> bool:
        """Удалить пользователя"""
        return self.repository.delete(user_id)

    def get_company_users(
        self, company_id: UUID, skip: int = 0, limit: int = 100
    ) -> list[dict]:
        """Получить всех пользователей компании"""
        users = self.repository.get_by_company(company_id, skip=skip, limit=limit)
        return [
            {
                "id": user.id,
                "email": user.email,
                "full_name": user.full_name,
                "role": user.role,
                "is_active": user.is_active,
                "created_at": user.created_at,
            }
            for user in users
        ]
