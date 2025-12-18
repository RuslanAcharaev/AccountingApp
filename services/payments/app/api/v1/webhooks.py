"""API эндпоинты для обработки вебхуков"""

import hashlib
import hmac
from datetime import datetime

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.models.payment import PaymentStatus
from app.schemas.webhook import BankWebhookPayload, BankWebhookResponse
from app.services.payment_service import PaymentService
from shared.database.session import get_db
from shared.utils.config import get_settings
from shared.utils.exceptions import NotFoundError, ValidationError
from shared.utils.logger import get_logger

logger = get_logger(__name__)
settings = get_settings()

router = APIRouter(prefix="/api/v1/webhooks", tags=["webhooks"])


def get_payment_service(db: Session = Depends(get_db)) -> PaymentService:
    """Dependency для получения сервиса платежей"""
    return PaymentService(db)


def verify_bank_signature(
    payload_bytes: bytes,
    signature: str,
    secret: str,
) -> bool:
    """
    Верифицировать подпись вебхука от банка.

    Использует HMAC-SHA256 для проверки подлинности запроса.
    Применяется constant-time comparison для защиты от timing атак.

    Args:
        payload_bytes: Тело запроса в байтах
        signature: Подпись из заголовка X-Bank-Signature
        secret: Секретный ключ для HMAC

    Returns:
        True если подпись валидна
    """
    expected_signature = hmac.new(
        key=secret.encode("utf-8"),
        msg=payload_bytes,
        digestmod=hashlib.sha256,
    ).hexdigest()

    # Constant-time comparison
    return hmac.compare_digest(expected_signature, signature)


def verify_timestamp(timestamp: datetime, max_age_seconds: int) -> bool:
    """
    Проверить, что timestamp не слишком старый (защита от replay атак).

    Args:
        timestamp: Время из payload
        max_age_seconds: Максимальный возраст в секундах

    Returns:
        True если timestamp в допустимых пределах
    """
    now = datetime.utcnow()
    age = abs((now - timestamp).total_seconds())
    return age <= max_age_seconds


@router.post(
    "/bank",
    response_model=BankWebhookResponse,
    summary="Вебхук от банка",
    description="Принимает уведомления от банка o статусе платежа",
)
async def bank_webhook(
    request: Request,
    x_bank_signature: str = Header(..., description="HMAC-SHA256 подпись payload"),
    x_bank_timestamp: str = Header(None, description="Timestamp отправки (ISO format)"),
    service: PaymentService = Depends(get_payment_service),
) -> BankWebhookResponse:
    """
    Обработать вебхук от банка.

    Порядок обработки:
    1. Верификация подписи (HMAC-SHA256)
    2. Проверка timestamp (защита от replay атак)
    3. Парсинг payload
    4. Обновление статуса платежа
    5. Отправка события PaymentCompleted (если успех)
    """
    # Читаем сырое тело запроса для верификации подписи
    payload_bytes = await request.body()

    # 1. Верификация подписи
    if not verify_bank_signature(
        payload_bytes=payload_bytes,
        signature=x_bank_signature,
        secret=settings.bank_webhook_secret,
    ):
        logger.warning(
            f"Invalid webhook signature. " f"Received: {x_bank_signature[:16]}..."
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid signature",
        )

    # 2. Парсинг payload
    try:
        payload = BankWebhookPayload.model_validate_json(payload_bytes)
    except Exception as e:
        logger.error(f"Failed to parse webhook payload: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid payload: {e}",
        ) from e

    logger.info(
        f"Received bank webhook: payment_id={payload.payment_id}, "
        f"status={payload.status}, bank_ref={payload.bank_reference}"
    )

    # 3. Проверка timestamp (защита от replay атак)
    if not verify_timestamp(payload.timestamp, settings.bank_webhook_max_age_seconds):
        logger.warning(
            f"Webhook timestamp too old: {payload.timestamp} "
            f"(max age: {settings.bank_webhook_max_age_seconds}s)"
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Webhook timestamp expired",
        )

    # 4. Обновление статуса платежа
    try:
        if payload.status == "processed":
            # Успешная обработка → статус completed
            service.change_status(
                payment_id=payload.payment_id,
                new_status=PaymentStatus.COMPLETED,
            )

            # TODO: Сохранить bank_reference в платеже (если нужно)
            # Можно добавить поле bank_reference в модель Payment

            logger.info(
                f"Payment {payload.payment_id} completed via webhook. "
                f"Bank reference: {payload.bank_reference}"
            )

            return BankWebhookResponse(
                success=True,
                message="Payment completed successfully",
                payment_id=payload.payment_id,
                new_status="completed",
            )

        else:
            # Отклонено банком → статус failed
            service.change_status(
                payment_id=payload.payment_id,
                new_status=PaymentStatus.FAILED,
            )

            logger.warning(
                f"Payment {payload.payment_id} rejected via webhook. "
                f"Reason: {payload.error_message}"
            )

            return BankWebhookResponse(
                success=True,
                message=f"Payment marked as failed: {payload.error_message}",
                payment_id=payload.payment_id,
                new_status="failed",
            )

    except NotFoundError as e:
        logger.error(f"Payment not found for webhook: {payload.payment_id}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Payment {payload.payment_id} not found",
        ) from e

    except ValidationError as e:
        # Например, платёж уже в финальном статусе
        logger.warning(
            f"Cannot update payment status: {e}. "
            f"Payment: {payload.payment_id}, webhook status: {payload.status}"
        )
        # Возвращаем 200, но c флагом success=False
        # Банку не нужно повторять запрос
        return BankWebhookResponse(
            success=False,
            message=str(e),
            payment_id=payload.payment_id,
        )

    except Exception as e:
        logger.error(
            f"Error processing bank webhook: {e}",
            exc_info=True,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal error processing webhook",
        ) from e
