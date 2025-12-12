"""Схемы для обработки вебхуков"""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class BankWebhookPayload(BaseModel):
    """
    Payload вебхука от банка.

    Банк отправляет этот payload после обработки платежа.
    """

    payment_id: UUID = Field(..., description="ID платежа в нашей системе")
    status: Literal["processed", "rejected"] = Field(
        ..., description="Статус обработки: processed (успех) или rejected (отклонён)"
    )
    bank_reference: str | None = Field(
        None, description="Референс банка (при успешной обработке)"
    )
    error_message: str | None = Field(
        None, description="Сообщение o6 ошибке (при отклонении)"
    )
    processed_at: datetime = Field(..., description="Время обработки в банке")
    timestamp: datetime = Field(
        default_factory=datetime.utcnow,
        description="Время отправки вебхука (для защиты от replay)",
    )


class BankWebhookResponse(BaseModel):
    """Ответ на вебхук"""

    success: bool
    message: str
    payment_id: UUID | None = None
    new_status: str | None = None
