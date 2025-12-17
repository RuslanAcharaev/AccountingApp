"""
Тесты Pydantic схем users сервиса.
"""

from uuid import uuid4

import pytest
from app.schemas.user import (
    CompanyCreate,
    CompanyUpdate,
    UserCreate,
    UserUpdate,
)
from pydantic import ValidationError

from shared.models.user import UserRole


class TestCompanySchemas:
    """Тесты схем компании"""

    def test_company_create_valid(self):
        """Валидные данные для создания компании"""
        data = CompanyCreate(
            name="OOO Тест",
            tax_system="osno",
            inn="1234567890",
            director_name="Иванов И.И.",
            legal_address="r. Москва",
        )

        assert data.name == "OOO Тест"
        assert data.tax_system == "osno"
        assert data.inn == "1234567890"

    def test_company_create_minimal(self):
        """Минимальные обязательные поля"""
        data = CompanyCreate(
            name="OOO Минимум",
            tax_system="usn",
        )

        assert data.name == "OOO Минимум"
        assert data.inn is None
        assert data.director_name is None

    def test_company_create_empty_name_fails(self):
        """Пустое имя компании — ошибка"""
        with pytest.raises(ValidationError) as exc_info:
            CompanyCreate(name="", tax_system="osno")

        errors = exc_info.value.errors()
        assert any(e["loc"] == ("name",) for e in errors)

    def test_company_create_name_too_long_fails(self):
        """Слишком длинное имя — ошибка"""
        with pytest.raises(ValidationError) as exc_info:
            CompanyCreate(
                name="A" * 300,  # > 255 символов
                tax_system="osno",
            )

        errors = exc_info.value.errors()
        assert any(e["loc"] == ("name",) for e in errors)

    def test_company_update_partial(self):
        """Частичное обновление компании"""
        data = CompanyUpdate(name="Новое название")

        assert data.name == "Новое название"
        assert data.tax_system is None
        assert data.inn is None

    def test_company_update_empty(self):
        """Пустое обновление (валидно)"""
        data = CompanyUpdate()

        assert data.name is None
        assert data.is_active is None


class TestUserSchemas:
    """Тесты схем пользователя"""

    def test_user_create_valid(self):
        """Валидные данные для создания пользователя"""
        company_id = uuid4()

        data = UserCreate(
            email="user@example.com",
            password="SecurePass123!",
            full_name="Тестовый Пользователь",
            company_id=company_id,
            role=UserRole.ACCOUNTANT,
        )

        assert data.email == "user@example.com"
        assert data.password == "SecurePass123!"
        assert data.company_id == company_id
        assert data.role == UserRole.ACCOUNTANT

    def test_user_create_invalid_email(self):
        """Невалидный email — ошибка"""
        with pytest.raises(ValidationError) as exc_info:
            UserCreate(
                email="not-an-email",
                password="SecurePass123!",
                company_id=uuid4(),
            )

        errors = exc_info.value.errors()
        assert any(e["loc"] == ("email",) for e in errors)

    def test_user_create_short_password(self):
        """Слишком короткий пароль — ошибка"""
        with pytest.raises(ValidationError) as exc_info:
            UserCreate(
                email="user@example.com",
                password="short",  # < 8 символов
                company_id=uuid4(),
            )

        errors = exc_info.value.errors()
        assert any(e["loc"] == ("password",) for e in errors)

    def test_user_create_default_role(self):
        """Роль по умолчанию — ACCOUNTANT"""
        data = UserCreate(
            email="user@example.com",
            password="SecurePass123!",
            company_id=uuid4(),
        )

        assert data.role == UserRole.ACCOUNTANT

    def test_user_update_partial(self):
        """Частичное обновление пользователя"""
        data = UserUpdate(full_name="Новое Имя")

        dump = data.model_dump(exclude_unset=True)
        assert dump == {"full_name": "Новое Имя"}

    def test_user_update_password_validation(self):
        """Валидация пароля при обновлении"""
        with pytest.raises(ValidationError):
            UserUpdate(password="short")  # < 8 символов

    def test_user_roles(self):
        """Проверка всех ролей пользователя"""
        for role in UserRole:
            data = UserCreate(
                email="user@example.com",
                password="SecurePass123!",
                company_id=uuid4(),
                role=role,
            )
            assert data.role == role
