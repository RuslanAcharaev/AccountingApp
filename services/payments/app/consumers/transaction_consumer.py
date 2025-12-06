"""Consumer для обработки событий проводок"""

import threading
from uuid import UUID

from shared.database.session import SessionLocal
from shared.models.events import EventType
from shared.utils.kafka_consumer import EventConsumer
from shared.utils.logger import get_logger

logger = get_logger(__name__)

TRANSACTIONS_TOPIC = "transactions"


class TransactionConsumer:
    """Consumer для получения уведомлений o созданных проводках"""

    def __init__(self):
        self.consumer = EventConsumer(
            topics=[TRANSACTIONS_TOPIC],
            group_id="payments-service-transactions",
            auto_offset_reset="earliest",
        )
        self._running = False
        self._thread: threading.Thread | None = None

    def _handle_event(self, event_data: dict) -> None:
        """Обработать событие"""
        event_type = event_data.get("event_type")

        try:
            if event_type == EventType.TRANSACTION_CREATED:
                self._handle_transaction_created(event_data)
            else:
                logger.debug(f"Ignoring event type: {event_type}")
        except Exception as e:
            logger.error(f"Error handling event {event_type}: {e}", exc_info=True)

    def _handle_transaction_created(self, event_data: dict) -> None:
        """Обработать событие создания проводки"""
        try:
            source_type = event_data.get("source_type")

            # Обрабатываем только проводки от платежей
            if source_type != "payment":
                return

            transaction_id = event_data.get("transaction_id")
            payment_id = event_data.get("source_id")

            if not transaction_id or not payment_id:
                logger.warning("Missing transaction_id or source_id in event")
                return

            logger.info(f"Linking transaction {transaction_id} to payment {payment_id}")

            # Обновляем платёж
            with SessionLocal() as db:
                from app.repositories.payment_repository import PaymentRepository

                repo = PaymentRepository(db)
                try:
                    repo.set_transaction(
                        payment_id=UUID(payment_id),
                        transaction_id=UUID(transaction_id),
                    )
                    logger.info(
                        f"Payment {payment_id} linked to transaction {transaction_id}"
                    )
                except Exception as e:
                    logger.error(f"Failed to link payment to transaction: {e}")

        except Exception as e:
            logger.error(
                f"Error processing transaction.created event: {e}", exc_info=True
            )

    def _consume_loop(self) -> None:
        """Цикл обработки"""
        logger.info("Starting transaction events consumer")
        self._running = True

        while self._running:
            try:
                self.consumer.consume_with_timeout(
                    event_handler=self._handle_event,
                    timeout_ms=1000,
                )
            except Exception as e:
                logger.error(f"Error in consumer loop: {e}", exc_info=True)
                if self._running:
                    import time

                    time.sleep(1)

        logger.info("Transaction events consumer stopped")

    def start(self) -> None:
        """Запустить consumer"""
        if self._running:
            return
        self._thread = threading.Thread(target=self._consume_loop, daemon=True)
        self._thread.start()
        logger.info("Transaction consumer thread started")

    def stop(self) -> None:
        """Остановить consumer"""
        self._running = False
        self.consumer.close()
        if self._thread:
            self._thread.join(timeout=5)
