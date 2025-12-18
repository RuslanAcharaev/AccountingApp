"""
Fixtures для юнит-тестов documents сервиса.
"""

from datetime import date
from decimal import Decimal
from typing import Generator
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

# Импорты как в сервисе
from app.models.document import Document, DocumentStatus, DocumentType  # noqa: F401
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
def sample_document_data(sample_company_id):
    """Данные для создания тестового документа"""
    return {
        "company_id": sample_company_id,
        "document_type": DocumentType.INVOICE,
        "document_number": "INV-2024-0001",
        "document_date": date.today(),
        "amount": Decimal("10000.00"),
        "currency": "RUB",
        "description": "Тестовый счёт",
        "status": DocumentStatus.DRAFT,
        "is_incoming": True,
    }


@pytest.fixture
def sample_document_with_counterparty(sample_document_data, sample_counterparty_id):
    """Документ c контрагентом"""
    return {
        **sample_document_data,
        "counterparty_id": sample_counterparty_id,
        "counterparty_name": "OOO Поставщик",
    }
