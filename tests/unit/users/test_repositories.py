"""
Тесты репозиториев users сервиса.
"""

from uuid import uuid4

import pytest
from app.repositories.company_repository import CompanyRepository
from app.repositories.user_repository import UserRepository

from shared.models.user import UserRole
from shared.utils.exceptions import NotFoundError


class TestCompanyRepository:
    """Тесты репозитория компаний"""

    def test_create_company(self, db_session, sample_company_data):
        """Создание компании"""
        repo = CompanyRepository(db_session)

        company = repo.create(**sample_company_data)

        assert company.id is not None
        assert company.name == sample_company_data["name"]
        assert company.inn == sample_company_data["inn"]
        assert company.is_active is True

    def test_get_company_by_id(self, db_session, sample_company_data):
        """Получение компании по ID"""
        repo = CompanyRepository(db_session)

        created = repo.create(**sample_company_data)
        found = repo.get_by_id(created.id)

        assert found is not None
        assert found.id == created.id
        assert found.name == created.name

    def test_get_company_by_id_not_found(self, db_session):
        """Несуществующая компания — None"""
        repo = CompanyRepository(db_session)

        result = repo.get_by_id(uuid4())

        assert result is None

    def test_get_company_by_inn(self, db_session, sample_company_data):
        """Получение компании по ИНН"""
        repo = CompanyRepository(db_session)

        created = repo.create(**sample_company_data)
        found = repo.get_by_inn(sample_company_data["inn"])

        assert found is not None
        assert found.id == created.id

    def test_update_company(self, db_session, sample_company_data):
        """Обновление компании"""
        repo = CompanyRepository(db_session)

        company = repo.create(**sample_company_data)
        updated = repo.update(company.id, name="Новое название")

        assert updated.name == "Новое название"
        assert updated.inn == sample_company_data["inn"]

    def test_update_company_not_found(self, db_session):
        """Обновление несуществующей компании — ошибка"""
        repo = CompanyRepository(db_session)

        with pytest.raises(NotFoundError):
            repo.update(uuid4(), name="Test")

    def test_delete_company(self, db_session, sample_company_data):
        """Удаление компании"""
        repo = CompanyRepository(db_session)

        company = repo.create(**sample_company_data)
        result = repo.delete(company.id)

        assert result is True
        assert repo.get_by_id(company.id) is None

    def test_deactivate_company(self, db_session, sample_company_data):
        """Деактивация компании"""
        repo = CompanyRepository(db_session)

        company = repo.create(**sample_company_data)
        assert company.is_active is True

        deactivated = repo.deactivate(company.id)

        assert deactivated.is_active is False


class TestUserRepository:
    """Тесты репозитория пользователей"""

    @pytest.fixture
    def company(self, db_session, sample_company_data):
        """Создаём компанию для тестов пользователей"""
        repo = CompanyRepository(db_session)
        return repo.create(**sample_company_data)

    def test_create_user(self, db_session, company):
        """Создание пользователя"""
        repo = UserRepository(db_session)

        user = repo.create(
            email="user@example.com",
            company_id=company.id,
            hashed_password="hashed_password_here",
            role=UserRole.ACCOUNTANT,
            full_name="Test User",
        )

        assert user.id is not None
        assert user.email == "user@example.com"
        assert user.company_id == company.id
        assert user.role == UserRole.ACCOUNTANT
        assert user.is_active is True

    def test_get_user_by_email(self, db_session, company):
        """Получение пользователя по email"""
        repo = UserRepository(db_session)

        created = repo.create(
            email="find.me@example.com",
            company_id=company.id,
            hashed_password="hashed",
        )

        found = repo.get_by_email("find.me@example.com")

        assert found is not None
        assert found.id == created.id

    def test_get_user_by_email_not_found(self, db_session):
        """Несуществующий email — None"""
        repo = UserRepository(db_session)

        result = repo.get_by_email("nonexistent@example.com")

        assert result is None

    def test_get_users_by_company(self, db_session, company):
        """Получение всех пользователей компании"""
        repo = UserRepository(db_session)

        for i in range(3):
            repo.create(
                email=f"user{i}@example.com",
                company_id=company.id,
                hashed_password="hashed",
            )

        users = repo.get_by_company(company.id)

        assert len(users) == 3

    def test_get_users_by_company_with_pagination(self, db_session, company):
        """Пагинация пользователей"""
        repo = UserRepository(db_session)

        for i in range(5):
            repo.create(
                email=f"page.user{i}@example.com",
                company_id=company.id,
                hashed_password="hashed",
            )

        page1 = repo.get_by_company(company.id, skip=0, limit=2)
        page2 = repo.get_by_company(company.id, skip=2, limit=2)

        assert len(page1) == 2
        assert len(page2) == 2

    def test_update_user(self, db_session, company):
        """Обновление пользователя"""
        repo = UserRepository(db_session)

        user = repo.create(
            email="update.me@example.com",
            company_id=company.id,
            hashed_password="hashed",
            full_name="Old Name",
        )

        updated = repo.update(user.id, full_name="New Name")

        assert updated.full_name == "New Name"
        assert updated.email == "update.me@example.com"

    def test_delete_user(self, db_session, company):
        """Удаление пользователя"""
        repo = UserRepository(db_session)

        user = repo.create(
            email="delete.me@example.com",
            company_id=company.id,
            hashed_password="hashed",
        )

        result = repo.delete(user.id)

        assert result is True
        assert repo.get_by_id(user.id) is None

    def test_activate_deactivate_user(self, db_session, company):
        """Активация и деактивация пользователя"""
        repo = UserRepository(db_session)

        user = repo.create(
            email="toggle@example.com",
            company_id=company.id,
            hashed_password="hashed",
        )

        assert user.is_active is True

        deactivated = repo.deactivate(user.id)
        assert deactivated.is_active is False

        activated = repo.activate(user.id)
        assert activated.is_active is True
