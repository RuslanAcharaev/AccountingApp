"""Репозиторий для работы c пользователями"""

from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.user import User
from shared.models.user import UserRole
from shared.utils.exceptions import NotFoundError


class UserRepository:
    """Репозиторий для CRUD операций c пользователями"""

    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        email: str,
        company_id: UUID,
        hashed_password: str,
        role: UserRole = UserRole.ACCOUNTANT,
        full_name: Optional[str] = None,
    ) -> User:
        """Создать нового пользователя"""
        user = User(
            email=email,
            company_id=company_id,
            hashed_password=hashed_password,
            role=role,
            full_name=full_name,
        )
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user

    def get_by_id(self, user_id: UUID) -> Optional[User]:
        """Получить пользователя по ID"""
        return self.db.query(User).filter(User.id == user_id).first()

    def get_by_email(self, email: str) -> Optional[User]:
        """Получить пользователя по email"""
        return self.db.query(User).filter(User.email == email).first()

    def get_by_company(
        self, company_id: UUID, skip: int = 0, limit: int = 100
    ) -> list[User]:
        """Получить всех пользователей компании"""
        return (
            self.db.query(User)
            .filter(User.company_id == company_id)
            .offset(skip)
            .limit(limit)
            .all()
        )

    def update(self, user_id: UUID, **kwargs) -> User:
        """Обновить пользователя"""
        user = self.get_by_id(user_id)
        if not user:
            raise NotFoundError("User", str(user_id))

        for key, value in kwargs.items():
            if hasattr(user, key) and value is not None:
                setattr(user, key, value)

        self.db.commit()
        self.db.refresh(user)
        return user

    def delete(self, user_id: UUID) -> bool:
        """Удалить пользователя"""
        user = self.get_by_id(user_id)
        if not user:
            raise NotFoundError("User", str(user_id))

        self.db.delete(user)
        self.db.commit()
        return True

    def activate(self, user_id: UUID) -> User:
        """Активировать пользователя"""
        return self.update(user_id, is_active=True)

    def deactivate(self, user_id: UUID) -> User:
        """Деактивировать пользователя"""
        return self.update(user_id, is_active=False)
