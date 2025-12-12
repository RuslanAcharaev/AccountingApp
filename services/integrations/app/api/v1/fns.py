"""API для взаимодействия c ФНС"""

from decimal import Decimal
from uuid import UUID

from app.adapters.fns import (
    SubmissionStatus,
    TaxDeclarationSubmission,
    fns_adapter,
)
from app.schemas.fns import (
    CheckStatusResponse,
    SubmitDeclarationRequest,
    SubmitDeclarationResponse,
    ValidateINNRequest,
    ValidateINNResponse,
)
from fastapi import APIRouter, HTTPException, status

from shared.clients.reports_client import get_reports_client
from shared.models.events import TaxDeclarationSubmittedEvent
from shared.utils.kafka_producer import send_event
from shared.utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/fns", tags=["ФНС"])

TAX_EVENTS_TOPIC = "tax_declarations"


@router.post(
    "/submit-declaration",
    response_model=SubmitDeclarationResponse,
    summary="Подать декларацию",
)
async def submit_declaration(request: SubmitDeclarationRequest):
    """
    Подать налоговую декларацию в ФНС.

    Возвращает ID заявки для последующей проверки статуса.
    """
    reports_client = get_reports_client()

    try:
        report_data = reports_client.get_report_data(request.report_id)

        if not report_data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Report {request.report_id} not found",
            )

        report_type = report_data.get("report_type")
        if report_type != "tax_declaration":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Report type must be 'tax_declaration', got '{report_type}'",
            )

        report_status = report_data.get("status")
        if report_status != "completed":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Report must be in 'completed' status, got '{report_status}'",
            )

        data = report_data.get("data", {})

        company_id = data.get("company_id")
        company_inn = data.get("company_inn", "")
        declaration_type = data.get("declaration_type", "usn_income")
        period_code = data.get("period_code", "")

        tax_calculation = data.get("tax_calculation", {})
        tax_amount = Decimal(str(tax_calculation.get("tax_amount", 0)))

        income_data = data.get("income", {})
        income_amount = Decimal(str(income_data.get("total", 0)))

        submission = TaxDeclarationSubmission(
            report_id=request.report_id,
            company_id=UUID(company_id),
            company_inn=company_inn,
            declaration_type=declaration_type,
            period_code=period_code,
            tax_amount=tax_amount,
            income_amount=income_amount,
        )

        result = await fns_adapter.submit_declaration(submission)

        try:
            reports_client = get_reports_client()
            reports_client._client.post(
                f"/api/v1/reports/{request.report_id}/submit-to-fns",
                params={"submission_id": result.submission_id},
            )
            logger.info(f"Marked report {request.report_id} as submitted to FNS")
        except Exception as e:
            logger.warning(f"Failed to update report status: {e}")

        return SubmitDeclarationResponse(
            submission_id=result.submission_id,
            status=result.status.value,
            message=result.message,
            report_id=request.report_id,
            company_inn=company_inn,
            tax_amount=tax_amount,
            period=period_code or data.get("period_name", ""),
        )

    except Exception as e:
        logger.error(f"Error submitting declaration: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        ) from e


@router.get(
    "/status/{submission_id}",
    response_model=CheckStatusResponse,
    summary="Проверить статус декларации",
)
async def check_declaration_status(submission_id: str):
    """
    Проверить статус поданной декларации.

    Статусы: received → processing → accepted/rejected
    """
    try:
        result = await fns_adapter.check_status(submission_id)

        # Если декларация принята — отправляем событие
        if result.status == SubmissionStatus.ACCEPTED:
            # Получаем данные заявки для события
            submission_data = fns_adapter._submissions.get(submission_id, {})

            if not submission_data.get("event_sent", False):
                original = submission_data.get("submission", {})

                if original:
                    event = TaxDeclarationSubmittedEvent(
                        report_id=UUID(original["report_id"]),
                        company_id=UUID(original["company_id"]),
                        submission_id=submission_id,
                        tax_amount=Decimal(str(original["tax_amount"])),
                        tax_period=original["period_code"],
                        status="accepted",
                        source_service="fns",
                    )

                    success = send_event(
                        event=event,
                        topic=TAX_EVENTS_TOPIC,
                        key=str(original["company_id"]),
                    )

                    if success:
                        submission_data["event_sent"] = True
                        logger.info(
                            f"Tax declaration {submission_id} accepted, event sent"
                        )
                    else:
                        logger.error(f"Failed to send event for {submission_id}!")
            else:
                logger.info(f"Event for {submission_id} already sent")

        return CheckStatusResponse(
            submission_id=result.submission_id,
            status=result.status.value,
            message=result.message,
            errors=result.errors,
            accepted_at=result.accepted_at.isoformat() if result.accepted_at else None,
        )

    except Exception as e:
        logger.error(f"Error checking status: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        ) from e


@router.post(
    "/validate-inn",
    response_model=ValidateINNResponse,
    summary="Проверить ИНН",
)
async def validate_inn(request: ValidateINNRequest):
    """
    Проверить ИНН контрагента в реестре ФНС.
    """
    try:
        result = await fns_adapter.validate_inn(request.inn)

        return ValidateINNResponse(
            found=result.get("found", False),
            inn=result.get("inn", request.inn),
            name=result.get("name"),
            status=result.get("status"),
            error=result.get("error"),
        )

    except Exception as e:
        logger.error(f"Error validating INN: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        ) from e
