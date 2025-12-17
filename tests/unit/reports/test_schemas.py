"""
Тесты Pydantic схем reports сервиса.
"""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from app.models.report import ReportStatus, ReportType
from app.schemas.report import ReportCreate
from pydantic import ValidationError


class TestReportCreateSchema:
    """Тесты схемы создания отчёта"""

    def test_create_valid_minimal(self):
        """Минимальные обязательные поля"""
        now = datetime.now(timezone.utc)
        period_from = now - timedelta(days=30)

        data = ReportCreate(
            company_id=uuid4(),
            report_type=ReportType.TRIAL_BALANCE,
            period_from=period_from,
            period_to=now,
        )

        assert data.report_type == ReportType.TRIAL_BALANCE
        assert data.name is None  # Будет сгенерировано сервисом
        assert data.period_from == period_from
        assert data.period_to == now

    def test_create_valid_with_name(self):
        """C указанным названием"""
        now = datetime.now(timezone.utc)

        data = ReportCreate(
            company_id=uuid4(),
            report_type=ReportType.BALANCE_SHEET,
            name="Мой баланс за январь",
            period_from=now - timedelta(days=30),
            period_to=now,
        )

        assert data.name == "Мой баланс за январь"

    def test_create_invalid_period_fails(self):
        """period_to < period_from — ошибка"""
        now = datetime.now(timezone.utc)

        with pytest.raises(ValidationError) as exc_info:
            ReportCreate(
                company_id=uuid4(),
                report_type=ReportType.TRIAL_BALANCE,
                period_from=now,
                period_to=now - timedelta(days=30),  # Раньше чем from!
            )

        errors = exc_info.value.errors()
        assert any("period_to" in str(e) for e in errors)

    def test_create_same_period_valid(self):
        """period_from == period_to — валидно (один день)"""
        now = datetime.now(timezone.utc)

        data = ReportCreate(
            company_id=uuid4(),
            report_type=ReportType.ACCOUNT_STATEMENT,
            period_from=now,
            period_to=now,
        )

        assert data.period_from == data.period_to

    def test_create_all_report_types(self):
        """Проверка всех типов отчётов"""
        now = datetime.now(timezone.utc)
        period_from = now - timedelta(days=30)

        for report_type in ReportType:
            data = ReportCreate(
                company_id=uuid4(),
                report_type=report_type,
                period_from=period_from,
                period_to=now,
            )
            assert data.report_type == report_type

    def test_create_name_too_long_fails(self):
        """Слишком длинное название — ошибка"""
        now = datetime.now(timezone.utc)

        with pytest.raises(ValidationError) as exc_info:
            ReportCreate(
                company_id=uuid4(),
                report_type=ReportType.TRIAL_BALANCE,
                name="X" * 300,  # > 255
                period_from=now - timedelta(days=30),
                period_to=now,
            )

        errors = exc_info.value.errors()
        assert any(e["loc"] == ("name",) for e in errors)


class TestReportTypes:
    """Тесты типов отчётов"""

    def test_all_report_types_exist(self):
        """Bce ожидаемые типы существуют"""
        expected_types = [
            "trial_balance",
            "balance_sheet",
            "income_statement",
            "account_statement",
            "tax_declaration",
        ]

        actual_types = [rt.value for rt in ReportType]

        for expected in expected_types:
            assert expected in actual_types


class TestReportStatuses:
    """Тесты статусов отчётов"""

    def test_all_statuses_exist(self):
        """Bce ожидаемые статусы существуют"""
        expected_statuses = [
            "pending",
            "processing",
            "completed",
            "failed",
            "submitted",
            "accepted",
            "rejected",
        ]

        actual_statuses = [rs.value for rs in ReportStatus]

        for expected in expected_statuses:
            assert expected in actual_statuses

    def test_fns_specific_statuses(self):
        """Статусы специфичные для ФНС"""
        fns_statuses = [
            ReportStatus.SUBMITTED,
            ReportStatus.ACCEPTED,
            ReportStatus.REJECTED,
        ]

        for status in fns_statuses:
            assert status in ReportStatus
