from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel


class ProcessPaymentRequest(BaseModel):
    """Запрос на обработку платежа"""

    payment_id: UUID
    company_id: UUID
    amount: Decimal
    currency: str = "RUB"
    recipient_account: str | None = None
    recipient_name: str | None = None
    description: str | None = None


class ProcessPaymentResponse(BaseModel):
    """Ответ на обработку платежа"""

    payment_id: UUID
    status: str
    bank_reference: str | None = None
    error_message: str | None = None


class CheckBalanceResponse(BaseModel):
    """Баланс счёта"""

    account: str
    balance: Decimal
    currency: str = "RUB"
