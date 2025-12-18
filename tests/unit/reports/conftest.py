"""
Fixtures для юнит-тестов reports сервиса.
"""

from datetime import datetime, timezone
from typing import Generator
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from app.models.report import ReportStatus, ReportType
from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session, sessionmaker

from shared.database.base import Base


# === Хак для SQLite: JSONB → JSON ===
@compiles(JSONB, "sqlite")
def compile_jsonb_sqlite(element, compiler, **kw):
    """Компилировать JSONB как JSON для SQLite"""
    return "JSON"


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
def mock_accounting_client():
    """Mock AccountingClient для тестов сервисов"""
    client = MagicMock()
    return client


@pytest.fixture
def sample_company_id():
    """UUID тестовой компании"""
    return uuid4()


@pytest.fixture
def sample_period():
    """Тестовый период для отчётов"""
    now = datetime.now(timezone.utc)
    return {
        "period_from": now.replace(day=1, hour=0, minute=0, second=0, microsecond=0),
        "period_to": now,
    }


@pytest.fixture
def sample_report_data(sample_company_id, sample_period):
    """Данные для создания тестового отчёта"""
    return {
        "company_id": sample_company_id,
        "report_type": ReportType.TRIAL_BALANCE,
        "name": "Оборотно-сальдовая ведомость за Январь 2024",
        "period_from": sample_period["period_from"],
        "period_to": sample_period["period_to"],
        "status": ReportStatus.PENDING,
    }


@pytest.fixture
def sample_tax_declaration_data(sample_company_id, sample_period):
    """Данные для создания налоговой декларации"""
    return {
        "company_id": sample_company_id,
        "report_type": ReportType.TAX_DECLARATION,
        "name": "Налоговая декларация за Q1 2024",
        "period_from": sample_period["period_from"],
        "period_to": sample_period["period_to"],
        "status": ReportStatus.PENDING,
    }
