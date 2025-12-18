"""Задачи для взаимодействия c ФНС"""

from decimal import Decimal
from uuid import UUID

from app.celery_app import celery_app
from app.models.report import ReportStatus
from shared.database.session import SessionLocal
from shared.models.events import TaxDeclarationSubmittedEvent
from shared.utils.kafka_producer import send_event
from shared.utils.logger import get_logger

logger = get_logger(__name__)

# URL сервиса интеграций
INTEGRATIONS_SERVICE_URL = "http://integrations-service:8000"
TAX_EVENTS_TOPIC = "tax_declarations"


@celery_app.task
def check_pending_fns_submissions():
    """
    Проверка статусов всех pending деклараций в ФНС.
    Запускается периодически через Celery Beat.
    """
    logger.info("Checking pending FNS submissions...")

    with SessionLocal() as db:
        from app.repositories.report_repository import ReportRepository

        repo = ReportRepository(db)

        # Получаем все отчёты co статусом SUBMITTED
        pending_reports = repo.get_pending_fns_submissions()

        if not pending_reports:
            logger.info("No pending FNS submissions found")
            return {"checked": 0, "updated": 0}

        logger.info(f"Found {len(pending_reports)} pending submissions")

        updated_count = 0

        for report in pending_reports:
            try:
                result = check_single_fns_submission(
                    report_id=str(report.id),
                    submission_id=report.fns_submission_id,
                    company_id=str(report.company_id),
                )

                if result.get("updated"):
                    updated_count += 1

            except Exception as e:
                logger.error(
                    f"Error checking submission {report.fns_submission_id}: {e}"
                )

        logger.info(f"Checked {len(pending_reports)}, updated {updated_count}")

        return {
            "checked": len(pending_reports),
            "updated": updated_count,
        }


@celery_app.task(
    bind=True,
    max_retries=3,
    default_retry_delay=30,
)
def check_single_fns_submission(
    self,
    report_id: str,
    submission_id: str,
    company_id: str,
) -> dict:
    """
    Проверить статус одной заявки в ФНС.
    """
    import httpx

    logger.info(f"Checking FNS submission {submission_id} for report {report_id}")

    try:
        # Запрос к сервису интеграций
        with httpx.Client(timeout=30.0) as client:
            response = client.get(
                f"{INTEGRATIONS_SERVICE_URL}/api/v1/integrations/fns/status/{submission_id}"
            )

            if response.status_code != 200:
                logger.warning(f"FNS status check failed: {response.status_code}")
                return {"updated": False, "error": f"HTTP {response.status_code}"}

            data = response.json()
            status = data.get("status")

            logger.info(f"FNS submission {submission_id} status: {status}")

            # Обновляем статус в БД
            with SessionLocal() as db:
                from app.repositories.report_repository import ReportRepository

                repo = ReportRepository(db)

                if status == "accepted":
                    repo.update_status(UUID(report_id), ReportStatus.ACCEPTED)

                    # Получаем данные отчёта для события
                    report = repo.get_by_id(UUID(report_id))
                    if report and report.result_data:
                        _send_tax_accepted_event(report, submission_id)

                    return {"updated": True, "status": "accepted"}

                elif status == "rejected":
                    errors = data.get("errors", [])
                    error_msg = "; ".join(errors) if errors else "Rejected by FNS"

                    repo.update_status(
                        UUID(report_id),
                        ReportStatus.REJECTED,
                        error_message=error_msg,
                    )

                    return {"updated": True, "status": "rejected", "error": error_msg}

                else:
                    # Всё ещё processing
                    return {"updated": False, "status": status}

    except Exception as e:
        logger.error(f"Error checking FNS submission: {e}", exc_info=True)
        raise self.retry(exc=e) from e


def _send_tax_accepted_event(report, submission_id: str):
    """Отправить событие o принятии декларации"""
    try:
        data = report.result_data
        tax_calculation = data.get("tax_calculation", {})

        event = TaxDeclarationSubmittedEvent(
            report_id=report.id,
            company_id=report.company_id,
            submission_id=submission_id,
            tax_amount=Decimal(str(tax_calculation.get("tax_amount", 0))),
            tax_period=data.get("period_code", ""),
            status="accepted",
            source_service="celery-fns-checker",
        )

        send_event(
            event=event,
            topic=TAX_EVENTS_TOPIC,
            key=str(report.company_id),
        )

        logger.info(f"Tax accepted event sent for report {report.id}")

    except Exception as e:
        logger.error(f"Failed to send tax event: {e}")
