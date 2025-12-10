"""Mock-адаптер для банка"""

import asyncio
import random
from datetime import datetime
from decimal import Decimal
from typing import Optional
from uuid import UUID

from pydantic import BaseModel

from shared.utils.logger import get_logger

logger = get_logger(__name__)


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


class BankAdapter:
    """
    Mock-адаптер для имитации взаимодействия c банком.

    Имитирует:
    - Задержку обработки (2 секунды)
    - Случайные ошибки (5% вероятность)
    """

    # Вероятность ошибки
    ERROR_PROBABILITY = 0.05

    # Задержка обработки (секунды)
    PROCESSING_DELAY = 2.0

    # Возможные ошибки
    POSSIBLE_ERRORS = (
        "Недостаточно средств на счёте",
        "Неверные реквизиты получателя",
        "Превышен лимит операций",
        "Счёт получателя заблокирован",
    )

    async def process_payment(
        self,
        request: BankPaymentRequest,
    ) -> BankPaymentResponse:
        """
        Обработать платёж.

        Имитирует отправку в банк и получение ответа.
        """
        logger.info(
            f"Processing payment {request.payment_id}: "
            f"{request.amount} {request.currency}"
        )

        # Имитация задержки обработки
        await asyncio.sleep(self.PROCESSING_DELAY)

        # Случайная ошибка
        if random.random() < self.ERROR_PROBABILITY:
            error = random.choice(self.POSSIBLE_ERRORS)
            logger.warning(f"Payment {request.payment_id} rejected: {error}")

            return BankPaymentResponse(
                payment_id=request.payment_id,
                status="rejected",
                error_message=error,
                processed_at=datetime.utcnow(),
            )

        # Успешная обработка
        bank_reference = f"BANK-{datetime.utcnow().strftime('%Y%m%d')}-{random.randint(100000, 999999)}"

        logger.info(
            f"Payment {request.payment_id} processed successfully: {bank_reference}"
        )

        return BankPaymentResponse(
            payment_id=request.payment_id,
            status="processed",
            bank_reference=bank_reference,
            processed_at=datetime.utcnow(),
        )

    async def check_balance(self, account: str) -> Decimal:
        """Проверить баланс счёта (mock)"""
        await asyncio.sleep(0.5)
        # Всегда возвращаем "достаточно"
        return Decimal("1000000.00")


# Глобальный экземпляр
bank_adapter = BankAdapter()
