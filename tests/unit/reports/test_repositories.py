"""
Тесты репозитория reports сервиса.
"""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from app.models.report import ReportStatus, ReportType
from app.repositories.report_repository import ReportRepository

from shared.utils.exceptions import NotFoundError


class TestReportRepositoryCreate:
    """Тесты создания отчёта"""

    def test_create_report(self, db_session, sample_report_data):
        """Создание отчёта"""
        repo = ReportRepository(db_session)

        report = repo.create(**sample_report_data)

        assert report.id is not None
        assert report.report_type == sample_report_data["report_type"]
        assert report.name == sample_report_data["name"]
        assert report.status == ReportStatus.PENDING

    def test_create_tax_declaration(self, db_session, sample_tax_declaration_data):
        """Создание налоговой декларации"""
        repo = ReportRepository(db_session)

        report = repo.create(**sample_tax_declaration_data)

        assert report.report_type == ReportType.TAX_DECLARATION
        assert report.is_tax_declaration is True


class TestReportRepositoryGet:
    """Тесты получения отчётов"""

    def test_get_by_id(self, db_session, sample_report_data):
        """Получение отчёта по ID"""
        repo = ReportRepository(db_session)

        created = repo.create(**sample_report_data)
        found = repo.get_by_id(created.id)

        assert found is not None
        assert found.id == created.id

    def test_get_by_id_not_found(self, db_session):
        """Несуществующий отчёт — None"""
        repo = ReportRepository(db_session)

        result = repo.get_by_id(uuid4())

        assert result is None


class TestReportRepositoryList:
    """Тесты списка отчётов"""

    def test_get_list_basic(self, db_session, sample_company_id, sample_period):
        """Получение списка отчётов"""
        repo = ReportRepository(db_session)

        for i, rt in enumerate(ReportType):
            repo.create(
                company_id=sample_company_id,
                report_type=rt,
                name=f"Отчёт {i}",
                period_from=sample_period["period_from"],
                period_to=sample_period["period_to"],
            )

        reports, total = repo.get_list(sample_company_id)

        assert len(reports) == len(ReportType)
        assert total == len(ReportType)

    def test_get_list_filter_by_type(
        self, db_session, sample_company_id, sample_period
    ):
        """Фильтр по типу отчёта"""
        repo = ReportRepository(db_session)

        # Создаём разные типы
        repo.create(
            company_id=sample_company_id,
            report_type=ReportType.TRIAL_BALANCE,
            name="OCB 1",
            period_from=sample_period["period_from"],
            period_to=sample_period["period_to"],
        )
        repo.create(
            company_id=sample_company_id,
            report_type=ReportType.TRIAL_BALANCE,
            name="OCB 2",
            period_from=sample_period["period_from"],
            period_to=sample_period["period_to"],
        )
        repo.create(
            company_id=sample_company_id,
            report_type=ReportType.BALANCE_SHEET,
            name="Баланс",
            period_from=sample_period["period_from"],
            period_to=sample_period["period_to"],
        )

        trial_balances, total = repo.get_list(
            sample_company_id,
            report_type=ReportType.TRIAL_BALANCE,
        )

        assert len(trial_balances) == 2
        assert total == 2

    def test_get_list_filter_by_status(
        self, db_session, sample_company_id, sample_period
    ):
        """Фильтр по статусу"""
        repo = ReportRepository(db_session)

        # PENDING
        repo.create(
            company_id=sample_company_id,
            report_type=ReportType.TRIAL_BALANCE,
            name="Pending",
            period_from=sample_period["period_from"],
            period_to=sample_period["period_to"],
            status=ReportStatus.PENDING,
        )

        # COMPLETED
        repo.create(
            company_id=sample_company_id,
            report_type=ReportType.TRIAL_BALANCE,
            name="Completed 1",
            period_from=sample_period["period_from"],
            period_to=sample_period["period_to"],
            status=ReportStatus.COMPLETED,
        )
        repo.create(
            company_id=sample_company_id,
            report_type=ReportType.TRIAL_BALANCE,
            name="Completed 2",
            period_from=sample_period["period_from"],
            period_to=sample_period["period_to"],
            status=ReportStatus.COMPLETED,
        )

        completed, total = repo.get_list(
            sample_company_id,
            status=ReportStatus.COMPLETED,
        )

        assert len(completed) == 2
        assert total == 2

    def test_get_list_pagination(self, db_session, sample_company_id, sample_period):
        """Пагинация списка"""
        repo = ReportRepository(db_session)

        for i in range(10):
            repo.create(
                company_id=sample_company_id,
                report_type=ReportType.TRIAL_BALANCE,
                name=f"Отчёт {i}",
                period_from=sample_period["period_from"],
                period_to=sample_period["period_to"],
            )

        page1, total = repo.get_list(sample_company_id, skip=0, limit=3)
        page2, _ = repo.get_list(sample_company_id, skip=3, limit=3)

        assert len(page1) == 3
        assert len(page2) == 3
        assert total == 10


class TestReportRepositoryUpdate:
    """Тесты обновления отчёта"""

    def test_update_status(self, db_session, sample_report_data):
        """Обновление статуса"""
        repo = ReportRepository(db_session)

        report = repo.create(**sample_report_data)
        assert report.status == ReportStatus.PENDING

        updated = repo.update_status(report.id, ReportStatus.PROCESSING)

        assert updated.status == ReportStatus.PROCESSING

    def test_update_status_with_error(self, db_session, sample_report_data):
        """Обновление статуса c ошибкой"""
        repo = ReportRepository(db_session)

        report = repo.create(**sample_report_data)

        updated = repo.update_status(
            report.id,
            ReportStatus.FAILED,
            error_message="He удалось получить данные",
        )

        assert updated.status == ReportStatus.FAILED
        assert updated.error_message == "He удалось получить данные"

    def test_save_result(self, db_session, sample_report_data):
        """Сохранение результата отчёта"""
        repo = ReportRepository(db_session)

        report = repo.create(**sample_report_data)

        result_data = {
            "accounts": [
                {
                    "number": "51",
                    "name": "Расчётные счета",
                    "debit": 100000,
                    "credit": 50000,
                },
                {"number": "60", "name": "Поставщики", "debit": 30000, "credit": 80000},
            ],
            "totals": {"debit": 130000, "credit": 130000},
        }

        updated = repo.save_result(report.id, result_data)

        assert updated.status == ReportStatus.COMPLETED
        assert updated.result_data == result_data
        assert updated.is_ready is True

    def test_update_celery_task_id(self, db_session, sample_report_data):
        """Обновление ID задачи Celery"""
        repo = ReportRepository(db_session)

        report = repo.create(**sample_report_data)
        task_id = "celery-task-12345"

        updated = repo.update_celery_task_id(report.id, task_id)

        assert updated.celery_task_id == task_id


class TestReportRepositoryFNS:
    """Тесты работы c ФНС"""

    def test_update_fns_submission(self, db_session, sample_tax_declaration_data):
        """Обновление ID заявки ФНС"""
        repo = ReportRepository(db_session)

        report = repo.create(**sample_tax_declaration_data)
        submission_id = "FNS-2024-001234"

        updated = repo.update_fns_submission(report.id, submission_id)

        assert updated.fns_submission_id == submission_id
        assert updated.status == ReportStatus.SUBMITTED

    def test_get_pending_fns_submissions(
        self, db_session, sample_company_id, sample_period
    ):
        """Получение отчётов, ожидающих ответа ФНС"""
        repo = ReportRepository(db_session)

        # Submitted декларация
        decl1 = repo.create(
            company_id=sample_company_id,
            report_type=ReportType.TAX_DECLARATION,
            name="Декларация 1",
            period_from=sample_period["period_from"],
            period_to=sample_period["period_to"],
        )
        repo.update_fns_submission(decl1.id, "FNS-001")

        # Submitted декларация 2
        decl2 = repo.create(
            company_id=sample_company_id,
            report_type=ReportType.TAX_DECLARATION,
            name="Декларация 2",
            period_from=sample_period["period_from"],
            period_to=sample_period["period_to"],
        )
        repo.update_fns_submission(decl2.id, "FNS-002")

        # Обычный отчёт (не должен попасть)
        repo.create(
            company_id=sample_company_id,
            report_type=ReportType.TRIAL_BALANCE,
            name="OCB",
            period_from=sample_period["period_from"],
            period_to=sample_period["period_to"],
        )

        pending = repo.get_pending_fns_submissions()

        assert len(pending) == 2
        assert all(r.report_type == ReportType.TAX_DECLARATION for r in pending)
        assert all(r.status == ReportStatus.SUBMITTED for r in pending)

    def test_report_is_awaiting_fns(self, db_session, sample_tax_declaration_data):
        """Проверка свойства is_awaiting_fns"""
        repo = ReportRepository(db_session)

        report = repo.create(**sample_tax_declaration_data)

        # До отправки
        assert report.is_awaiting_fns is False

        # После отправки
        repo.update_fns_submission(report.id, "FNS-001")
        db_session.refresh(report)

        assert report.is_awaiting_fns is True


class TestReportRepositoryDelete:
    """Тесты удаления отчётов"""

    def test_delete_report(self, db_session, sample_report_data):
        """Удаление отчёта"""
        repo = ReportRepository(db_session)

        report = repo.create(**sample_report_data)
        result = repo.delete(report.id)

        assert result is True
        assert repo.get_by_id(report.id) is None

    def test_delete_not_found(self, db_session):
        """Удаление несуществующего — ошибка"""
        repo = ReportRepository(db_session)

        with pytest.raises(NotFoundError):
            repo.delete(uuid4())

    def test_delete_old_failed(self, db_session, sample_company_id, sample_period):
        """Удаление старых failed отчётов"""
        repo = ReportRepository(db_session)

        # Создаём failed отчёты
        for i in range(3):
            repo.create(
                company_id=sample_company_id,
                report_type=ReportType.TRIAL_BALANCE,
                name=f"Failed {i}",
                period_from=sample_period["period_from"],
                period_to=sample_period["period_to"],
                status=ReportStatus.FAILED,
            )

        # Создаём completed (не должен удалиться)
        repo.create(
            company_id=sample_company_id,
            report_type=ReportType.TRIAL_BALANCE,
            name="Completed",
            period_from=sample_period["period_from"],
            period_to=sample_period["period_to"],
            status=ReportStatus.COMPLETED,
        )

        # Удаляем failed старше "будущего" (все)
        future = datetime.now(timezone.utc) + timedelta(days=1)
        deleted_count = repo.delete_old_failed(future)

        assert deleted_count == 3

        # Проверяем что completed остался
        reports, total = repo.get_list(sample_company_id)
        assert total == 1
        assert reports[0].status == ReportStatus.COMPLETED
