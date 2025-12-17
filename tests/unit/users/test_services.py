"""
Тесты сервисного слоя users.
"""

from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from app.schemas.user import UserCreate, UserUpdate
from app.services.user_service import UserService

from shared.models.user import UserRole
from shared.utils.exceptions import ValidationError


class TestPasswordHashing:
    """Тесты хеширования паролей"""

    def test_hash_password(self):
        """Пароль хешируется"""
        password = "SecurePassword123!"
        hashed = UserService.hash_password(password)

        assert hashed != password
        assert len(hashed) > 20

    def test_hash_password_different_each_time(self):
        """Каждый раз разный хеш (соль)"""
        password = "SecurePassword123!"

        hash1 = UserService.hash_password(password)
        hash2 = UserService.hash_password(password)

        assert hash1 != hash2

    def test_verify_password_correct(self):
        """Верный пароль проходит проверку"""
        password = "SecurePassword123!"
        hashed = UserService.hash_password(password)

        assert UserService.verify_password(password, hashed) is True

    def test_verify_password_incorrect(self):
        """Неверный пароль не проходит проверку"""
        password = "SecurePassword123!"
        hashed = UserService.hash_password(password)

        assert UserService.verify_password("WrongPassword", hashed) is False


class TestUserServiceCreateUser:
    """Тесты создания пользователя"""

    def test_create_user_success(self, mock_db_session):
        """Успешное создание пользователя"""
        service = UserService(mock_db_session)

        company_id = uuid4()
        user_data = UserCreate(
            email="newuser@example.com",
            password="SecurePass123!",
            full_name="New User",
            company_id=company_id,
            role=UserRole.ACCOUNTANT,
        )

        with patch.object(service.repository, "get_by_email", return_value=None):
            mock_user = MagicMock()
            mock_user.id = uuid4()
            mock_user.email = user_data.email
            mock_user.full_name = user_data.full_name
            mock_user.role = user_data.role
            mock_user.company_id = company_id
            mock_user.is_active = True
            mock_user.created_at = "2024-01-01T00:00:00"

            with patch.object(service.repository, "create", return_value=mock_user):
                result = service.create_user(user_data)

        assert result["email"] == user_data.email
        assert result["full_name"] == user_data.full_name
        assert result["role"] == UserRole.ACCOUNTANT

    def test_create_user_duplicate_email(self, mock_db_session):
        """Дубликат email — ошибка"""
        service = UserService(mock_db_session)

        company_id = uuid4()
        user_data = UserCreate(
            email="existing@example.com",
            password="SecurePass123!",
            company_id=company_id,
        )

        existing_user = MagicMock()
        existing_user.email = user_data.email

        with patch.object(
            service.repository, "get_by_email", return_value=existing_user
        ):
            with pytest.raises(ValidationError) as exc_info:
                service.create_user(user_data)

        assert "email" in str(exc_info.value).lower()


class TestUserServiceUpdateUser:
    """Тесты обновления пользователя"""

    def test_update_user_password_hashed(self, mock_db_session):
        """При обновлении пароль хешируется"""
        service = UserService(mock_db_session)

        user_id = uuid4()
        update_data = UserUpdate(password="NewSecurePass123!")

        mock_user = MagicMock()
        mock_user.id = user_id
        mock_user.email = "user@example.com"
        mock_user.full_name = "User"
        mock_user.role = UserRole.ACCOUNTANT
        mock_user.company_id = uuid4()
        mock_user.is_active = True
        mock_user.updated_at = "2024-01-02T00:00:00"

        with patch.object(
            service.repository, "update", return_value=mock_user
        ) as mock_update:
            service.update_user(user_id, update_data)

        call_kwargs = mock_update.call_args[1]
        assert "hashed_password" in call_kwargs
        assert call_kwargs["hashed_password"] != "NewSecurePass123!"
        assert "password" not in call_kwargs

    def test_update_user_email_uniqueness_check(self, mock_db_session):
        """При обновлении email проверяется уникальность"""
        service = UserService(mock_db_session)

        user_id = uuid4()
        other_user_id = uuid4()
        update_data = UserUpdate(email="taken@example.com")

        other_user = MagicMock()
        other_user.id = other_user_id
        other_user.email = "taken@example.com"

        with patch.object(service.repository, "get_by_email", return_value=other_user):
            with pytest.raises(ValidationError) as exc_info:
                service.update_user(user_id, update_data)

        assert "email" in str(exc_info.value).lower()
