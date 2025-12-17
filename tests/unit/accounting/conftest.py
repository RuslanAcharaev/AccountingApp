"""
Fixtures для юнит-тестов accounting сервиса.
"""

from datetime import date
from decimal import Decimal
from typing import Generator
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

# Импорты как в сервисе
from app.models.account import Account  # noqa: F401
from app.models.transaction import Transaction  # noqa: F401
from app.repositories.account_repository import AccountRepository
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from shared.database.base import Base
from shared.models.accounting import AccountType


@pytest.fixture(scope="function")
def db_engine():
    """In-memory SQLite для тестов"""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture(scope="function")
def db_session(db_engine) -> Generator[Session, None, None]:
    """Сессия БД для тестов"""
    SessionLocal = sessionmaker(bind=db_engine)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture
def mock_db_session():
    """Mock сессии для тестов сервисов"""
    return MagicMock(spec=Session)


@pytest.fixture
def mock_users_client():
    """Mock UsersClient для тестов сервисов"""
    client = MagicMock()
    # По умолчанию validate_company ничего не возвращает (успех)
    client.validate_company.return_value = None
    return client


@pytest.fixture
def sample_company_id():
    """UUID тестовой компании"""
    return uuid4()


@pytest.fixture
def sample_account_data(sample_company_id):
    """Данные для создания тестового счёта"""
    return {
        "company_id": sample_company_id,
        "number": "51",
        "name": "Расчётные счета",
        "type": AccountType.ASSET,
    }


@pytest.fixture
def sample_transaction_data(sample_company_id):
    """Данные для создания тестовой проводки"""
    return {
        "company_id": sample_company_id,
        "transaction_date": date.today(),
        "amount": Decimal("10000.00"),
        "description": "Тестовая проводка",
    }


@pytest.fixture
def created_accounts(db_session, sample_company_id):
    """
    Создаёт набор счетов для тестов проводок.
    Возвращает dict c ключами: asset, liability, expense, revenue
    """
    repo = AccountRepository(db_session)

    accounts = {
        "asset": repo.create(
            company_id=sample_company_id,
            number="51",
            name="Расчётные счета",
            type=AccountType.ASSET,
        ),
        "liability": repo.create(
            company_id=sample_company_id,
            number="60",
            name="Расчёты c поставщиками",
            type=AccountType.LIABILITY,
        ),
        "expense": repo.create(
            company_id=sample_company_id,
            number="26",
            name="Общехозяйственные расходы",
            type=AccountType.EXPENSE,
        ),
        "revenue": repo.create(
            company_id=sample_company_id,
            number="90",
            name="Продажи",
            type=AccountType.REVENUE,
        ),
    }

    return accounts
