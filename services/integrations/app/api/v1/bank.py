"""API для взаимодействия c банком"""

from app.adapters.bank import BankPaymentRequest, bank_adapter
from app.schemas.bank import (
    CheckBalanceResponse,
    ProcessPaymentRequest,
    ProcessPaymentResponse,
)
from fastapi import APIRouter, HTTPException, status

from shared.utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/bank", tags=["Банк"])


@router.post(
    "/process-payment",
    response_model=ProcessPaymentResponse,
    summary="Обработать платёж",
)
async def process_payment(request: ProcessPaymentRequest):
    """
    Обработать платёж через банк (синхронный режим).

    Для асинхронной обработки используется Kafka consumer.
    """
    try:
        bank_request = BankPaymentRequest(
            payment_id=request.payment_id,
            company_id=request.company_id,
            amount=request.amount,
            currency=request.currency,
            recipient_account=request.recipient_account,
            recipient_name=request.recipient_name,
            description=request.description,
        )

        result = await bank_adapter.process_payment(bank_request)

        return ProcessPaymentResponse(
            payment_id=result.payment_id,
            status=result.status,
            bank_reference=result.bank_reference,
            error_message=result.error_message,
        )

    except Exception as e:
        logger.error(f"Error processing payment: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        ) from e


@router.get(
    "/balance/{account}",
    response_model=CheckBalanceResponse,
    summary="Проверить баланс",
)
async def check_balance(account: str):
    """Проверить баланс счёта (mock)"""
    try:
        balance = await bank_adapter.check_balance(account)

        return CheckBalanceResponse(
            account=account,
            balance=balance,
        )

    except Exception as e:
        logger.error(f"Error checking balance: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        ) from e
