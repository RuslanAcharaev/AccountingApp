"""Сервис для работы c отчетами"""

from datetime import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.report import ReportStatus, ReportType
from app.repositories.report_repository import ReportRepository
from app.schemas.report import (
    ReportCreate,
    ReportDataResponse,
    ReportResponse,
)
from app.services.generators import (
    AccountStatementGenerator,
    BaseReportGenerator,
    TaxDeclarationGenerator,
    TrialBalanceGenerator,
)
from shared.clients.accounting_client import AccountingClient, get_accounting_client
from shared.clients.users_client import UsersClient
from shared.utils.exceptions import NotFoundError, ValidationError
from shared.utils.logger import get_logger

logger = get_logger(__name__)


# Названия отчетов по умолчанию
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

        # Регистрируем генераторы
        self._generators: dict[ReportType, BaseReportGenerator] = {
            ReportType.TRIAL_BALANCE: TrialBalanceGenerator(self.accounting_client),
            ReportType.ACCOUNT_STATEMENT: AccountStatementGenerator(
                self.accounting_client
            ),
            ReportType.TAX_DECLARATION: TaxDeclarationGenerator(),
        }

    def _get_generator(self, report_type: ReportType) -> BaseReportGenerator:
        """Получить генератор для типа отчета"""
        generator = self._generators.get(report_type)
        if not generator:
            raise ValidationError(
                f"Report type '{report_type.value}' is not supported yet",
                field="report_type",
            )
        return generator

    def _generate_report_name(
        self, report_type: ReportType, period_from: datetime
    ) -> str:
        """Сгенерировать название отчета"""
        base_name = DEFAULT_REPORT_NAMES.get(report_type, "Отчет")
        return f"{base_name} за {period_from.strftime('%B %Y')}"

    def create_and_generate(self, data: ReportCreate) -> ReportResponse:
        """
        Создать и сразу сгенерировать отчет.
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

        # Создаем запись
        report = self.repository.create(
            company_id=data.company_id,
            report_type=data.report_type,
            name=report_name,
            period_from=data.period_from,
            period_to=data.period_to,
            status=ReportStatus.PROCESSING,
        )

        # Генерируем отчет
        try:
            generator = self._get_generator(data.report_type)
            result_data = generator.generate(
                company_id=str(data.company_id),
                period_from=data.period_from,
                period_to=data.period_to,
            )

            # Сохраняем результат
            report = self.repository.save_result(
                report_id=report.id,
                result_data=result_data,
            )

            logger.info(f"Generated report {report.id}: {report.report_type.value}")

        except Exception as e:
            logger.error(f"Failed to generate report {report.id}: {e}")
            self.repository.update_status(
                report_id=report.id,
                status=ReportStatus.FAILED,
                error_message=str(e),
            )
            raise ValidationError(
                f"Failed to generate report: {e}",
                field="report_type",
            ) from e

        return ReportResponse.model_validate(report)

    def get_report(self, report_id: UUID) -> ReportResponse:
        """Получить метаданные отчета"""
        report = self.repository.get_by_id(report_id)
        if not report:
            raise NotFoundError("Report", str(report_id))
        return ReportResponse.model_validate(report)

    def get_report_data(self, report_id: UUID) -> ReportDataResponse:
        """Получить данные отчета"""
        report = self.repository.get_by_id(report_id)
        if not report:
            raise NotFoundError("Report", str(report_id))

        return ReportDataResponse(
            id=report.id,
            report_type=report.report_type,
            name=report.name,
            period_from=report.period_from,
            period_to=report.period_to,
            status=report.status,
            data=report.result_data,
        )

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

    def get_available_report_types(self) -> list[dict[str, str]]:
        """Получить список доступных типов отчетов"""
        return [
            {
                "type": rt.value,
                "name": DEFAULT_REPORT_NAMES.get(rt, rt.value),
                "available": rt in self._generators,
            }
            for rt in ReportType
        ]
