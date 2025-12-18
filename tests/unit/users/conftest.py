"""
Fixtures для юнит-тестов users сервиса.
"""

from typing import Generator
from unittest.mock import MagicMock

import pytest
from app.models.user import Company, User  # noqa: F401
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
def sample_company_data():
    return {
        "name": "OOO Тестовая Компания",
        "tax_system": "osno",
        "inn": "1234567890",
        "director_name": "Иванов Иван Иванович",
        "legal_address": "r. Москва, ул. Тестовая, д. 1",
    }
