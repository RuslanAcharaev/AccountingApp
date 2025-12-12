"""Задачи для генерации отчётов"""

from datetime import datetime
from uuid import UUID

from app.celery_app import celery_app
from app.models.report import ReportStatus, ReportType
from shared.database.session import SessionLocal
from shared.utils.logger import get_logger

logger = get_logger(__name__)


@celery_app.task(
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    autoretry_for=(Exception,),
)
def generate_report_task(
    self,
    report_id: str,
    company_id: str,
    report_type: str,
    period_from: str,
    period_to: str,
):
    """
    Задача генерации отчёта.

    Args:
        report_id: ID отчёта
        company_id: ID компании
        report_type: Тип отчёта
        period_from: Начало периода (ISO format)
        period_to: Конец периода (ISO format)
    """
    logger.warning(f"Starting report generation: {report_id}")

    with SessionLocal() as db:
        try:
            from app.repositories.report_repository import ReportRepository
            from app.services.generators import (
                AccountStatementGenerator,
                TaxDeclarationGenerator,
                TrialBalanceGenerator,
            )

            repo = ReportRepository(db)

            # Обновляем статус на PROCESSING
            repo.update_status(UUID(report_id), ReportStatus.PROCESSING)

            # Выбираем генератор
            generators = {
                ReportType.TRIAL_BALANCE.value: TrialBalanceGenerator,
                ReportType.ACCOUNT_STATEMENT.value: AccountStatementGenerator,
                ReportType.TAX_DECLARATION.value: TaxDeclarationGenerator,
            }

            generator_class = generators.get(report_type)
            if not generator_class:
                raise ValueError(f"Unknown report type: {report_type}")

            generator = generator_class()

            # Генерируем
            result_data = generator.generate(
                company_id=company_id,
                period_from=datetime.fromisoformat(period_from),
                period_to=datetime.fromisoformat(period_to),
            )

            # Сохраняем результат
            repo.save_result(
                report_id=UUID(report_id),
                result_data=result_data,
            )

            logger.info(f"Report {report_id} generated successfully")

            return {
                "status": "success",
                "report_id": report_id,
            }

        except Exception as e:
            logger.error(f"Failed to generate report {report_id}: {e}", exc_info=True)

            # Обновляем статус на FAILED
            try:
                repo.update_status(
                    UUID(report_id),
                    ReportStatus.FAILED,
                    error_message=str(e),
                )
            except Exception:
                pass

            raise


@celery_app.task
def cleanup_old_failed_reports():
    """
    Очистка старых failed отчётов (старше 30 дней).
    Запускается раз в день.
    """
    logger.info("Starting cleanup of old failed reports")

    with SessionLocal() as db:
        from datetime import timedelta

        from app.repositories.report_repository import ReportRepository

        repo = ReportRepository(db)

        # Удаляем failed отчёты старше 30 дней
        cutoff_date = datetime.utcnow() - timedelta(days=30)

        deleted_count = repo.delete_old_failed(cutoff_date)

        logger.info(f"Cleaned up {deleted_count} old failed reports")

        return {"deleted": deleted_count}
