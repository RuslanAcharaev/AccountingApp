"""
Fixtures для юнит-тестов payments сервиса.
"""

from datetime import date
from decimal import Decimal
from typing import Generator
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

# Импорты как в сервисе
from app.models.payment import (
    PaymentMethod,
    PaymentStatus,
    PaymentType,
)
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from shared.database.base import Base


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
    client.validate_company.return_value = None
    return client


@pytest.fixture
def sample_company_id():
    """UUID тестовой компании"""
    return uuid4()


@pytest.fixture
def sample_counterparty_id():
    """UUID тестового контрагента"""
    return uuid4()


@pytest.fixture
def sample_incoming_payment_data(sample_company_id):
    """Данные для создания входящего платежа"""
    return {
        "company_id": sample_company_id,
        "payment_type": PaymentType.INCOMING,
        "payment_number": "PAY-IN-2024-0001",
        "payment_date": date.today(),
        "amount": Decimal("50000.00"),
        "currency": "RUB",
        "payment_method": PaymentMethod.BANK_TRANSFER,
        "description": "Оплата по счёту №123",
        "status": PaymentStatus.PENDING,
    }


@pytest.fixture
def sample_outgoing_payment_data(sample_company_id, sample_counterparty_id):
    """Данные для создания исходящего платежа"""
    return {
        "company_id": sample_company_id,
        "payment_type": PaymentType.OUTGOING,
        "payment_number": "PAY-OUT-2024-0001",
        "payment_date": date.today(),
        "amount": Decimal("25000.00"),
        "currency": "RUB",
        "payment_method": PaymentMethod.BANK_TRANSFER,
        "counterparty_id": sample_counterparty_id,
        "counterparty_name": "OOO Поставщик",
        "bank_account": "40702810400000012345",
        "bank_name": "Сбербанк",
        "description": "Оплата поставщику",
        "status": PaymentStatus.PENDING,
    }
