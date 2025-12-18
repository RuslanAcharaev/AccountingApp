"""Сервис для работы c отчетами"""

from datetime import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.report import ReportStatus, ReportType
from app.repositories.report_repository import ReportRepository
from app.schemas.report import ReportCreate, ReportResponse
from app.tasks.report_tasks import generate_report_task
from shared.clients.accounting_client import AccountingClient, get_accounting_client
from shared.clients.users_client import UsersClient
from shared.utils.exceptions import NotFoundError, ValidationError
from shared.utils.logger import get_logger

logger = get_logger(__name__)


DEFAULT_REPORT_NAMES = {
    ReportType.TRIAL_BALANCE: "Оборотно-сальдовая ведомость",
    ReportType.BALANCE_SHEET: "Бухгалтерский баланс",
    ReportType.INCOME_STATEMENT: "Отчет o прибылях и убытках",
    ReportType.ACCOUNT_STATEMENT: "Карточка счета",
    ReportType.TAX_DECLARATION: "Налоговая декларация",
}


class ReportService:
    """Сервис для бизнес-логики работы c отчетами"""

    def __init__(
        self,
        db: Session,
        users_client: UsersClient | None = None,
        accounting_client: AccountingClient | None = None,
    ):
        self.repository = ReportRepository(db)
        self.users_client = users_client or UsersClient()
        self.accounting_client = accounting_client or get_accounting_client()

    def create_report(self, data: ReportCreate) -> ReportResponse:
        """
        Создать и запустить задачу на генерацию отчета.
        """
        # Валидируем компанию
        try:
            self.users_client.validate_company(data.company_id)
        except Exception as e:
            if isinstance(e, (ValidationError, NotFoundError)):
                raise
            raise ValidationError(
                f"Failed to validate company: {e!s}",
                field="company_id",
            ) from e

        # Определяем название
        report_name = data.name or self._generate_report_name(
            data.report_type,
            data.period_from,
        )

        # Создаем запись в базе данных
        report = self.repository.create(
            company_id=data.company_id,
            report_type=data.report_type,
            name=report_name,
            period_from=data.period_from,
            period_to=data.period_to,
            status=ReportStatus.PENDING,
        )

        logger.info(f"Created report {report.id} with status PENDING")

        # Запускаем генерацию в фоне через Celery
        task = generate_report_task.delay(
            report_id=str(report.id),
            company_id=str(data.company_id),
            report_type=data.report_type.value,
            period_from=data.period_from.isoformat(),
            period_to=data.period_to.isoformat(),
        )

        # Сохраняем ID задачи
        self.repository.update_celery_task_id(report.id, task.id)

        logger.info(f"Started Celery task {task.id} for report {report.id}")

        return ReportResponse.model_validate(report)

    def get_report(self, report_id: UUID) -> ReportResponse:
        """Получить метаданные отчета"""
        report = self.repository.get_by_id(report_id)
        if not report:
            raise NotFoundError("Report", str(report_id))
        return ReportResponse.model_validate(report)

    def get_report_status(self, report_id: UUID) -> dict:
        """
        Получить статус генерации отчёта.

        Включает статус задачи Celery если есть.
        """
        report = self.repository.get_by_id(report_id)
        if not report:
            raise NotFoundError("Report", str(report_id))

        result = {
            "report_id": str(report.id),
            "status": report.status.value,
            "error_message": report.error_message,
        }

        # Если есть задача Celery — проверяем её статус
        if report.celery_task_id:
            from app.celery_app import celery_app

            task_result = celery_app.AsyncResult(report.celery_task_id)
            result["task"] = {
                "id": report.celery_task_id,
                "state": task_result.state,
                "ready": task_result.ready(),
            }

        return result

    def get_report_data(self, report_id: UUID) -> dict:
        """Получить данные отчета"""
        report = self.repository.get_by_id(report_id)
        if not report:
            raise NotFoundError("Report", str(report_id))

        return {
            "id": str(report.id),
            "report_type": report.report_type.value,
            "name": report.name,
            "period_from": report.period_from.isoformat(),
            "period_to": report.period_to.isoformat(),
            "status": report.status.value,
            "data": report.result_data,
        }

    def get_reports(
        self,
        company_id: UUID,
        skip: int = 0,
        limit: int = 100,
        report_type: Optional[ReportType] = None,
        status: Optional[ReportStatus] = None,
    ) -> tuple[list[ReportResponse], int]:
        """Получить список отчетов компании"""
        reports, total = self.repository.get_list(
            company_id=company_id,
            skip=skip,
            limit=limit,
            report_type=report_type,
            status=status,
        )
        return (
            [ReportResponse.model_validate(r) for r in reports],
            total,
        )

    def delete_report(self, report_id: UUID) -> bool:
        """Удалить отчет"""
        return self.repository.delete(report_id)

    def submit_to_fns(self, report_id: UUID, submission_id: str) -> ReportResponse:
        """
        Отметить что декларация отправлена в ФНС.

        Вызывается после успешной отправки в /integrations/fns/submit-declaration
        """
        report = self.repository.update_fns_submission(report_id, submission_id)
        logger.info(f"Report {report_id} submitted to FNS: {submission_id}")
        return ReportResponse.model_validate(report)

    def get_available_report_types(self) -> list[dict[str, str]]:
        """Получить список доступных типов отчетов"""
        return [
            {
                "type": rt.value,
                "name": DEFAULT_REPORT_NAMES.get(rt, rt.value),
            }
            for rt in ReportType
        ]

    def _generate_report_name(
        self, report_type: ReportType, period_from: datetime
    ) -> str:
        """Сгенерировать название отчета"""
        base_name = DEFAULT_REPORT_NAMES.get(report_type, "Отчет")
        return f"{base_name} за {period_from.strftime('%B %Y')}"
