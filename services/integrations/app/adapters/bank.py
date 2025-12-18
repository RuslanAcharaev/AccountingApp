"""Mock-адаптер для банка c взаимодействием через Webhook"""

import asyncio
import hashlib
import hmac
import random
from datetime import datetime
from decimal import Decimal

import httpx
from app.schemas.bank import BankPaymentRequest, BankPaymentResponse, BankWebhookPayload

from shared.utils.config import get_settings
from shared.utils.logger import get_logger

logger = get_logger(__name__)
settings = get_settings()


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

    def __init__(self):
        self._http_client: httpx.AsyncClient | None = None

    async def _get_http_client(self) -> httpx.AsyncClient:
        """Получить или создать HTTP клиент"""
        if self._http_client is None or self._http_client.is_closed:
            self._http_client = httpx.AsyncClient(
                timeout=settings.bank_webhook_timeout,
            )
        return self._http_client

    def _generate_signature(self, payload_json: str) -> str:
        """
        Сгенерировать HMAC-SHA256 подпись для пэйлоада.

        Args:
            payload_json: JSON строка пэйлоада

        Returns:
            Hex-encoded HMAC-SHA256 подпись
        """
        signature = hmac.new(
            key=settings.bank_webhook_secret.encode("utf-8"),
            msg=payload_json.encode("utf-8"),
            digestmod=hashlib.sha256,
        ).hexdigest()
        return signature

    async def _send_webhook(
        self,
        response: BankPaymentResponse,
    ) -> bool:
        """
        Отправить вебхук в Payments Service.

        Args:
            response: Результат обработки платежа

        Returns:
            True если вебхук успешно отправлен
        """
        webhook_payload = BankWebhookPayload(
            payment_id=response.payment_id,
            status=response.status,
            bank_reference=response.bank_reference,
            error_message=response.error_message,
            processed_at=response.processed_at,
            timestamp=datetime.utcnow(),
        )

        payload_json = webhook_payload.model_dump_json()
        signature = self._generate_signature(payload_json)

        headers = {
            "Content-Type": "application/json",
            "X-Bank-Signature": signature,
            "X-Bank-Timestamp": webhook_payload.timestamp.isoformat(),
        }

        try:
            client = await self._get_http_client()

            logger.info(
                f"Sending webhook to {settings.bank_webhook_url} "
                f"for payment {response.payment_id}"
            )

            http_response = await client.post(
                settings.bank_webhook_url,
                content=payload_json,
                headers=headers,
            )

            if http_response.status_code == 200:
                logger.info(
                    f"Webhook delivered successfully for payment {response.payment_id}"
                )
                return True
            else:
                logger.error(
                    f"Webhook delivery failed: {http_response.status_code} "
                    f"- {http_response.text}"
                )
                return False

        except httpx.TimeoutException:
            logger.error(f"Webhook timeout for payment {response.payment_id}")
            return False

        except Exception as e:
            logger.error(
                f"Error sending webhook for payment {response.payment_id}: {e}",
                exc_info=True,
            )
            return False

    async def process_payment(
        self,
        request: BankPaymentRequest,
    ) -> BankPaymentResponse:
        """
        Обработать платёж.

        Имитирует отправку в банк, получение ответа и отправку вебхука в Payments Service.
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
        else:
            # Успешная обработка
            bank_reference = f"BANK-{datetime.utcnow().strftime('%Y%m%d')}-{random.randint(100000, 999999)}"

            logger.info(
                f"Payment {request.payment_id} processed successfully: {bank_reference}"
            )

            response = BankPaymentResponse(
                payment_id=request.payment_id,
                status="processed",
                bank_reference=bank_reference,
                processed_at=datetime.utcnow(),
            )

        webhook_sent = await self._send_webhook(response)

        if not webhook_sent:
            logger.warning(
                f"Webhook delivery failed for payment {request.payment_id}. "
                f"Payment status: {response.status}"
            )

        return response

    async def check_balance(self, account: str) -> Decimal:
        """Проверить баланс счёта (mock)"""
        await asyncio.sleep(0.5)
        # Всегда возвращаем "достаточно"
        return Decimal("1000000.00")

    async def close(self) -> None:
        """Закрыть HTTP клиент"""
        if self._http_client and not self._http_client.is_closed:
            await self._http_client.aclose()
            self._http_client = None


# Глобальный экземпляр
bank_adapter = BankAdapter()
