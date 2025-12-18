from datetime import datetime
from decimal import Decimal
from typing import Optional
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


class BankPaymentRequest(BaseModel):
    """Запрос на обработку платежа"""

    payment_id: UUID
    company_id: UUID
    amount: Decimal
    currency: str
    recipient_account: Optional[str] = None
    recipient_name: Optional[str] = None
    description: Optional[str] = None


class BankPaymentResponse(BaseModel):
    """Ответ банка"""

    payment_id: UUID
    status: str  # "processed" | "rejected"
    bank_reference: Optional[str] = None
    error_message: Optional[str] = None
    processed_at: datetime


class BankWebhookPayload(BaseModel):
    """Payload вебхука, отправляемого в Payments Service"""

    payment_id: UUID
    status: str  # "processed" | "rejected"
    bank_reference: Optional[str] = None
    error_message: Optional[str] = None
    processed_at: datetime
    timestamp: datetime
