"""Consumer для обработки событий платежей"""

import threading
from datetime import datetime
from decimal import Decimal
from typing import Optional
from uuid import UUID

from shared.database.session import SessionLocal
from shared.models.accounting_config import get_payment_accounts
from shared.models.events import (
    EventType,
    PaymentCompletedEvent,
    TransactionCreatedEvent,
)
from shared.utils.kafka_consumer import EventConsumer
from shared.utils.kafka_producer import send_event
from shared.utils.logger import get_logger

logger = get_logger(__name__)

# Топики
PAYMENTS_COMPLETED_TOPIC = "payments_completed"
TRANSACTIONS_TOPIC = "transactions"


class PaymentConsumer:
    """Consumer для обработки событий платежей"""

    def __init__(self):
        self.consumer = EventConsumer(
            topics=[PAYMENTS_COMPLETED_TOPIC],
            group_id="accounting-service-payments",
            auto_offset_reset="earliest",
        )
        self._running = False
        self._thread: threading.Thread | None = None

    def _handle_event(self, event_data: dict) -> None:
        """Обработать событие"""
        event_type = event_data.get("event_type")

        try:
            if event_type == EventType.PAYMENT_COMPLETED:
                self._handle_payment_completed(event_data)
            else:
                logger.debug(f"Ignoring event type: {event_type}")
        except Exception as e:
            logger.error(f"Error handling event {event_type}: {e}", exc_info=True)

    def _handle_payment_completed(self, event_data: dict) -> None:
        """Обработать событие проведённого платежа"""
        try:
            event = PaymentCompletedEvent(**event_data)

            logger.info(
                f"Processing PaymentCompleted: payment_id={event.payment_id}, "
                f"type={event.payment_type}, amount={event.amount}"
            )

            # Получаем маппинг счетов
            account_mapping = get_payment_accounts(
                payment_type=event.payment_type,
                payment_method=event.payment_method,
            )

            # Создаём проводку
            with SessionLocal() as db:
                transaction_id = self._create_transaction(
                    db=db,
                    company_id=event.company_id,
                    debit_account_number=account_mapping.debit_account,
                    credit_account_number=account_mapping.credit_account,
                    amount=event.amount,
                    transaction_date=datetime.fromisoformat(event.payment_date).date(),
                    description=self._build_description(event),
                    payment_id=event.payment_id,
                )

            if transaction_id:
                logger.info(
                    f"Created transaction {transaction_id} for payment {event.payment_id}"
                )

                # Отправляем событие o создании проводки
                self._publish_transaction_created(
                    transaction_id=transaction_id,
                    company_id=event.company_id,
                    payment_id=event.payment_id,
                    amount=event.amount,
                )
            else:
                logger.error(
                    f"Failed to create transaction for payment {event.payment_id}"
                )

        except Exception as e:
            logger.error(
                f"Error processing payment.completed event: {e}", exc_info=True
            )

    def _create_transaction(
        self,
        db,
        company_id: UUID,
        debit_account_number: str,
        credit_account_number: str,
        amount: Decimal,
        transaction_date,
        description: str,
        payment_id: UUID,
    ) -> Optional[UUID]:
        """Создать бухгалтерскую проводку"""
        from app.repositories.account_repository import AccountRepository
        from app.repositories.transaction_repository import TransactionRepository

        try:
            account_repo = AccountRepository(db)
            transaction_repo = TransactionRepository(db)

            # Находим счета по номерам
            debit_account = account_repo.get_by_number(company_id, debit_account_number)
            credit_account = account_repo.get_by_number(
                company_id, credit_account_number
            )

            if not debit_account:
                logger.error(
                    f"Debit account {debit_account_number} not found for company {company_id}"
                )
                return None

            if not credit_account:
                logger.error(
                    f"Credit account {credit_account_number} not found for company {company_id}"
                )
                return None

            # Проверяем баланс (предупреждение, не блокируем)
            if credit_account.balance < amount:
                logger.warning(
                    f"Account {credit_account.number} balance ({credit_account.balance}) "
                    f"is less than payment amount ({amount}). Balance will become negative."
                )

            # Создаём проводку
            transaction = transaction_repo.create(
                company_id=company_id,
                debit_account_id=debit_account.id,
                credit_account_id=credit_account.id,
                amount=amount,
                transaction_date=transaction_date,
                description=description,
                document_id=payment_id,  # Используем document_id для связи c платежом
            )

            # Обновляем балансы счетов
            account_repo.update_balance(debit_account.id, amount)  # Дебет +
            account_repo.update_balance(credit_account.id, -amount)  # Кредит -

            return transaction.id

        except Exception as e:
            logger.error(f"Error creating transaction: {e}", exc_info=True)
            db.rollback()
            return None

    def _build_description(self, event: PaymentCompletedEvent) -> str:
        """Сформировать описание проводки"""
        type_text = "Поступление" if event.payment_type == "incoming" else "Оплата"
        counterparty = event.counterparty_name or "контрагент не указан"

        if event.description:
            return f"{type_text} от {counterparty}: {event.description}"
        return f"{type_text} от {counterparty}"

    def _publish_transaction_created(
        self,
        transaction_id: UUID,
        company_id: UUID,
        payment_id: UUID,
        amount: Decimal,
    ) -> None:
        """Отправить событие o созданной проводке"""
        try:
            event = TransactionCreatedEvent(
                transaction_id=transaction_id,
                company_id=company_id,
                debit_account_id=UUID(int=0),
                credit_account_id=UUID(int=0),
                amount=amount,
                description="Auto-created from payment",
                source_type="payment",
                source_id=payment_id,
                source_service="accounting-service",
            )

            send_event(
                event=event,
                topic=TRANSACTIONS_TOPIC,
                key=str(company_id),
            )

        except Exception as e:
            logger.error(f"Error publishing transaction event: {e}")

    def _consume_loop(self) -> None:
        """Цикл обработки событий"""
        logger.info("Starting payment events consumer")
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

        logger.info("Payment events consumer stopped")

    def start(self) -> None:
        """Запустить consumer"""
        if self._running:
            logger.warning("Consumer is already running")
            return

        self._thread = threading.Thread(target=self._consume_loop, daemon=True)
        self._thread.start()
        logger.info("Payment consumer thread started")

    def stop(self) -> None:
        """Остановить consumer"""
        logger.info("Stopping payment events consumer")
        self._running = False
        self.consumer.close()
        if self._thread:
            self._thread.join(timeout=5)
            logger.info("Payment consumer thread stopped")
