"""Consumer для обработки платежей через банк"""

import asyncio
from decimal import Decimal
from uuid import UUID

from app.adapters.bank import BankPaymentRequest, bank_adapter

from shared.clients.payments_client import get_payments_client
from shared.models.events import EventType
from shared.utils.kafka_consumer import EventConsumer
from shared.utils.logger import get_logger

logger = get_logger(__name__)

PAYMENTS_TOPIC = "payments"


class PaymentBankConsumer:
    """
    Consumer для обработки платежей через mock-банк.

    Слушает события PaymentCreated и обрабатывает их через банк.
    После обработки обновляет статус платежа через Payments Client.
    """

    def __init__(self):
        self.consumer = EventConsumer(
            topics=[PAYMENTS_TOPIC],
            group_id="integrations-service-bank",
            auto_offset_reset="earliest",
        )
        self.payments_client = get_payments_client()
        self._running = False
        self._loop: asyncio.AbstractEventLoop | None = None

    def _handle_event(self, event_data: dict) -> None:
        """Обработать событие (синхронная обёртка)"""
        event_type = event_data.get("event_type")

        if event_type != EventType.PAYMENT_CREATED:
            logger.debug(f"Ignoring event type: {event_type}")
            return

        # Запускаем async обработку
        if self._loop:
            asyncio.run_coroutine_threadsafe(
                self._process_payment(event_data),
                self._loop,
            )

    async def _process_payment(self, event_data: dict) -> None:
        """Обработать платёж через банк"""
        payment_id = None

        try:
            payment_id = event_data.get("payment_id")
            company_id = event_data.get("company_id")
            amount = Decimal(str(event_data.get("amount", 0)))
            currency = event_data.get("currency", "RUB")

            logger.info(f"Processing payment {payment_id} through bank")

            # Создаём запрос в банк
            request = BankPaymentRequest(
                payment_id=UUID(payment_id),
                company_id=UUID(company_id),
                amount=amount,
                currency=currency,
                recipient_account=event_data.get("recipient_account"),
                recipient_name=event_data.get("counterparty_name"),
                description=event_data.get("description"),
            )

            # Обрабатываем через банк
            response = await bank_adapter.process_payment(request)

            # Определяем статус для платежа
            if response.status == "processed":
                logger.info(
                    f"Payment {payment_id} processed successfully, "
                    f"bank_reference: {response.bank_reference}"
                )

                # Обновляем статус на completed
                result = self.payments_client.update_status(
                    payment_id=UUID(payment_id),
                    status="completed",
                    bank_reference=response.bank_reference,
                )

                if result:
                    logger.info(f"Payment {payment_id} status updated to completed")
                else:
                    logger.error(f"Failed to update payment {payment_id} status")
            else:
                logger.warning(
                    f"Payment {payment_id} rejected by bank: {response.error_message}"
                )

                # Обновляем статус на failed
                result = self.payments_client.update_status(
                    payment_id=UUID(payment_id),
                    status="failed",
                    error_message=response.error_message,
                )

                if result:
                    logger.info(f"Payment {payment_id} status updated to failed")

        except Exception as e:
            logger.error(f"Error processing payment {payment_id}: {e}", exc_info=True)

            # Пытаемся обновить статус на failed
            if payment_id:
                try:
                    self.payments_client.update_status(
                        payment_id=UUID(payment_id),
                        status="failed",
                        error_message=str(e),
                    )
                except Exception:
                    pass

    def start(self, loop: asyncio.AbstractEventLoop) -> None:
        """Запустить consumer"""
        import threading

        self._loop = loop
        self._running = True

        def consume_loop():
            logger.info("Starting bank payment consumer")
            while self._running:
                try:
                    self.consumer.consume_with_timeout(
                        event_handler=self._handle_event,
                        timeout_ms=1000,
                    )
                except Exception as e:
                    logger.error(f"Consumer error: {e}")
                    if self._running:
                        import time

                        time.sleep(1)
            logger.info("Bank payment consumer stopped")

        thread = threading.Thread(target=consume_loop, daemon=True)
        thread.start()

    def stop(self) -> None:
        """Остановить consumer"""
        self._running = False
        self.consumer.close()


payment_bank_consumer = PaymentBankConsumer()
