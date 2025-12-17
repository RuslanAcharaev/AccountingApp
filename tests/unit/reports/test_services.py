"""
Тесты сервисного слоя reports.
"""

from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from app.models.report import ReportStatus, ReportType
from app.schemas.report import ReportCreate
from app.services.report_service import DEFAULT_REPORT_NAMES, ReportService

from shared.utils.exceptions import NotFoundError


class TestReportServiceCreate:
    """Тесты создания отчёта"""

    def test_create_report_success(
        self, mock_db_session, mock_users_client, mock_accounting_client
    ):
        """Успешное создание отчёта"""
        service = ReportService(
            mock_db_session, mock_users_client, mock_accounting_client
        )

        company_id = uuid4()
        now = datetime.now(timezone.utc)

        data = ReportCreate(
            company_id=company_id,
            report_type=ReportType.TRIAL_BALANCE,
            period_from=now - timedelta(days=30),
            period_to=now,
        )

        mock_report = MagicMock()
        mock_report.id = uuid4()
        mock_report.company_id = company_id
        mock_report.report_type = ReportType.TRIAL_BALANCE
        mock_report.name = "Оборотно-сальдовая ведомость за January 2024"
        mock_report.period_from = data.period_from
        mock_report.period_to = data.period_to
        mock_report.status = ReportStatus.PENDING
        mock_report.error_message = None
        mock_report.created_at = now
        mock_report.updated_at = None

        mock_task = MagicMock()
        mock_task.id = "celery-task-123"

        with patch.object(service.repository, "create", return_value=mock_report):
            with patch.object(
                service.repository, "update_celery_task_id", return_value=mock_report
            ):
                with patch(
                    "app.services.report_service.generate_report_task"
                ) as mock_celery:
                    mock_celery.delay.return_value = mock_task
                    result = service.create_report(data)

        assert result.report_type == ReportType.TRIAL_BALANCE
        assert result.status == ReportStatus.PENDING
        mock_users_client.validate_company.assert_called_once_with(company_id)
        mock_celery.delay.assert_called_once()

    def test_create_report_with_custom_name(
        self, mock_db_session, mock_users_client, mock_accounting_client
    ):
        """Создание отчёта c указанным названием"""
        service = ReportService(
            mock_db_session, mock_users_client, mock_accounting_client
        )

        company_id = uuid4()
        now = datetime.now(timezone.utc)
        custom_name = "Мой особенный отчёт"

        data = ReportCreate(
            company_id=company_id,
            report_type=ReportType.BALANCE_SHEET,
            name=custom_name,
            period_from=now - timedelta(days=30),
            period_to=now,
        )

        mock_report = MagicMock()
        mock_report.id = uuid4()
        mock_report.company_id = company_id
        mock_report.report_type = ReportType.BALANCE_SHEET
        mock_report.name = custom_name
        mock_report.period_from = data.period_from
        mock_report.period_to = data.period_to
        mock_report.status = ReportStatus.PENDING
        mock_report.error_message = None
        mock_report.created_at = now
        mock_report.updated_at = None

        mock_task = MagicMock()
        mock_task.id = "celery-task-456"

        with patch.object(service.repository, "create", return_value=mock_report):
            with patch.object(
                service.repository, "update_celery_task_id", return_value=mock_report
            ):
                with patch(
                    "app.services.report_service.generate_report_task"
                ) as mock_celery:
                    mock_celery.delay.return_value = mock_task
                    result = service.create_report(data)

        assert result.name == custom_name

    def test_create_report_invalid_company_fails(
        self, mock_db_session, mock_users_client, mock_accounting_client
    ):
        """Несуществующая компания — ошибка"""
        mock_users_client.validate_company.side_effect = NotFoundError("Company", "xxx")

        service = ReportService(
            mock_db_session, mock_users_client, mock_accounting_client
        )

        now = datetime.now(timezone.utc)
        data = ReportCreate(
            company_id=uuid4(),
            report_type=ReportType.TRIAL_BALANCE,
            period_from=now - timedelta(days=30),
            period_to=now,
        )

        with pytest.raises(NotFoundError):
            service.create_report(data)


class TestReportServiceGet:
    """Тесты получения отчётов"""

    def test_get_report(
        self, mock_db_session, mock_users_client, mock_accounting_client
    ):
        """Получение отчёта по ID"""
        service = ReportService(
            mock_db_session, mock_users_client, mock_accounting_client
        )

        report_id = uuid4()
        now = datetime.now(timezone.utc)

        mock_report = MagicMock()
        mock_report.id = report_id
        mock_report.company_id = uuid4()
        mock_report.report_type = ReportType.TRIAL_BALANCE
        mock_report.name = "OCB"
        mock_report.period_from = now - timedelta(days=30)
        mock_report.period_to = now
        mock_report.status = ReportStatus.COMPLETED
        mock_report.error_message = None
        mock_report.created_at = now
        mock_report.updated_at = None

        with patch.object(service.repository, "get_by_id", return_value=mock_report):
            result = service.get_report(report_id)

        assert result.id == report_id

    def test_get_report_not_found(
        self, mock_db_session, mock_users_client, mock_accounting_client
    ):
        """Несуществующий отчёт — ошибка"""
        service = ReportService(
            mock_db_session, mock_users_client, mock_accounting_client
        )

        with patch.object(service.repository, "get_by_id", return_value=None):
            with pytest.raises(NotFoundError):
                service.get_report(uuid4())

    def test_get_report_data(
        self, mock_db_session, mock_users_client, mock_accounting_client
    ):
        """Получение данных отчёта"""
        service = ReportService(
            mock_db_session, mock_users_client, mock_accounting_client
        )

        report_id = uuid4()
        now = datetime.now(timezone.utc)

        result_data = {
            "accounts": [
                {"number": "51", "balance": 100000},
            ],
            "totals": {"balance": 100000},
        }

        mock_report = MagicMock()
        mock_report.id = report_id
        mock_report.report_type = ReportType.TRIAL_BALANCE
        mock_report.name = "OCB"
        mock_report.period_from = now - timedelta(days=30)
        mock_report.period_to = now
        mock_report.status = ReportStatus.COMPLETED
        mock_report.result_data = result_data

        with patch.object(service.repository, "get_by_id", return_value=mock_report):
            result = service.get_report_data(report_id)

        assert result["data"] == result_data
        assert result["status"] == "completed"


class TestReportServiceStatus:
    """Тесты проверки статуса"""

    def test_get_report_status_without_celery(
        self, mock_db_session, mock_users_client, mock_accounting_client
    ):
        """Получение статуса без Celery"""
        service = ReportService(
            mock_db_session, mock_users_client, mock_accounting_client
        )

        report_id = uuid4()

        mock_report = MagicMock()
        mock_report.id = report_id
        mock_report.status = ReportStatus.PROCESSING
        mock_report.error_message = None
        mock_report.celery_task_id = None

        with patch.object(service.repository, "get_by_id", return_value=mock_report):
            result = service.get_report_status(report_id)

        assert result["status"] == "processing"
        assert "task" not in result

    def test_get_report_status_with_celery(
        self, mock_db_session, mock_users_client, mock_accounting_client
    ):
        """Получение статуса c информацией o Celery задаче"""
        service = ReportService(
            mock_db_session, mock_users_client, mock_accounting_client
        )

        report_id = uuid4()
        task_id = "celery-task-789"

        mock_report = MagicMock()
        mock_report.id = report_id
        mock_report.status = ReportStatus.PROCESSING
        mock_report.error_message = None
        mock_report.celery_task_id = task_id

        mock_task_result = MagicMock()
        mock_task_result.state = "STARTED"
        mock_task_result.ready.return_value = False

        with patch.object(service.repository, "get_by_id", return_value=mock_report):
            # Патчим celery_app там, где он импортируется в report_service
            with patch("app.celery_app.celery_app") as mock_celery:
                mock_celery.AsyncResult.return_value = mock_task_result
                result = service.get_report_status(report_id)

        assert result["status"] == "processing"
        assert result["task"]["id"] == task_id
        assert result["task"]["state"] == "STARTED"
        assert result["task"]["ready"] is False


class TestReportServiceFNS:
    """Тесты работы c ФНС"""

    def test_submit_to_fns(
        self, mock_db_session, mock_users_client, mock_accounting_client
    ):
        """Отметка o6 отправке в ФНС"""
        service = ReportService(
            mock_db_session, mock_users_client, mock_accounting_client
        )

        report_id = uuid4()
        submission_id = "FNS-2024-001234"
        now = datetime.now(timezone.utc)

        mock_report = MagicMock()
        mock_report.id = report_id
        mock_report.company_id = uuid4()
        mock_report.report_type = ReportType.TAX_DECLARATION
        mock_report.name = "Декларация"
        mock_report.period_from = now - timedelta(days=90)
        mock_report.period_to = now
        mock_report.status = ReportStatus.SUBMITTED
        mock_report.fns_submission_id = submission_id
        mock_report.error_message = None
        mock_report.created_at = now
        mock_report.updated_at = now

        with patch.object(
            service.repository, "update_fns_submission", return_value=mock_report
        ):
            result = service.submit_to_fns(report_id, submission_id)

        assert result.status == ReportStatus.SUBMITTED


class TestReportServiceDelete:
    """Тесты удаления отчётов"""

    def test_delete_report(
        self, mock_db_session, mock_users_client, mock_accounting_client
    ):
        """Удаление отчёта"""
        service = ReportService(
            mock_db_session, mock_users_client, mock_accounting_client
        )

        report_id = uuid4()

        with patch.object(service.repository, "delete", return_value=True):
            result = service.delete_report(report_id)

        assert result is True


class TestReportServiceHelpers:
    """Тесты вспомогательных методов"""

    def test_get_available_report_types(
        self, mock_db_session, mock_users_client, mock_accounting_client
    ):
        """Получение списка доступных типов отчётов"""
        service = ReportService(
            mock_db_session, mock_users_client, mock_accounting_client
        )

        types = service.get_available_report_types()

        assert len(types) == len(ReportType)

        # Проверяем структуру
        for item in types:
            assert "type" in item
            assert "name" in item

    def test_generate_report_name(
        self, mock_db_session, mock_users_client, mock_accounting_client
    ):
        """Генерация названия отчёта"""
        service = ReportService(
            mock_db_session, mock_users_client, mock_accounting_client
        )

        period_from = datetime(2024, 1, 15, tzinfo=timezone.utc)

        name = service._generate_report_name(ReportType.TRIAL_BALANCE, period_from)

        assert "Оборотно-сальдовая ведомость" in name
        assert "January" in name or "2024" in name  # Зависит от локали

    def test_default_report_names_exist(self):
        """Bce типы имеют дефолтные названия"""
        for rt in ReportType:
            assert rt in DEFAULT_REPORT_NAMES


class TestReportServiceList:
    """Тесты списка отчётов"""

    def test_get_reports(
        self, mock_db_session, mock_users_client, mock_accounting_client
    ):
        """Получение списка отчётов компании"""
        service = ReportService(
            mock_db_session, mock_users_client, mock_accounting_client
        )

        company_id = uuid4()
        now = datetime.now(timezone.utc)

        mock_reports = []
        for i in range(3):
            mock_report = MagicMock()
            mock_report.id = uuid4()
            mock_report.company_id = company_id
            mock_report.report_type = ReportType.TRIAL_BALANCE
            mock_report.name = f"Отчёт {i}"
            mock_report.period_from = now - timedelta(days=30)
            mock_report.period_to = now
            mock_report.status = ReportStatus.COMPLETED
            mock_report.error_message = None
            mock_report.created_at = now
            mock_report.updated_at = None
            mock_reports.append(mock_report)

        with patch.object(
            service.repository, "get_list", return_value=(mock_reports, 3)
        ):
            reports, total = service.get_reports(company_id)

        assert len(reports) == 3
        assert total == 3

    def test_get_reports_with_filters(
        self, mock_db_session, mock_users_client, mock_accounting_client
    ):
        """Получение списка c фильтрами"""
        service = ReportService(
            mock_db_session, mock_users_client, mock_accounting_client
        )

        company_id = uuid4()

        with patch.object(
            service.repository, "get_list", return_value=([], 0)
        ) as mock_get_list:
            service.get_reports(
                company_id,
                report_type=ReportType.TAX_DECLARATION,
                status=ReportStatus.SUBMITTED,
            )

        # Проверяем что фильтры переданы
        call_kwargs = mock_get_list.call_args[1]
        assert call_kwargs["report_type"] == ReportType.TAX_DECLARATION
        assert call_kwargs["status"] == ReportStatus.SUBMITTED
