"""Consumer для создания проводки по налогу"""

import threading
from decimal import Decimal
from uuid import UUID

from shared.database.session import SessionLocal
from shared.models.events import EventType
from shared.utils.kafka_consumer import EventConsumer
from shared.utils.logger import get_logger

logger = get_logger(__name__)

TAX_EVENTS_TOPIC = "tax_declarations"


class TaxDeclarationConsumer:
    """
    Consumer для обработки принятых налоговых деклараций.

    При получении события TaxDeclarationSubmitted:
    - Создаёт проводку начисления налога
    - Дт 99 "Прибыли и убытки" → Кт 68.12 "YCH"
    """

    def __init__(self):
        self.consumer = EventConsumer(
            topics=[TAX_EVENTS_TOPIC],
            group_id="accounting-service-tax",
            auto_offset_reset="earliest",
        )
        self._running = False
        self._thread: threading.Thread | None = None

    def _handle_event(self, event_data: dict) -> None:
        """Обработать событие"""
        event_type = event_data.get("event_type")

        try:
            if event_type == EventType.TAX_DECLARATION_SUBMITTED:
                self._handle_tax_accepted(event_data)
        except Exception as e:
            logger.error(f"Error handling event: {e}", exc_info=True)

    def _handle_tax_accepted(self, event_data: dict) -> None:
        """Создать проводку по начислению налога"""
        try:
            company_id = event_data.get("company_id")
            tax_amount = Decimal(str(event_data.get("tax_amount", 0)))
            tax_period = event_data.get("tax_period", "")
            submission_id = event_data.get("submission_id", "")

            if tax_amount <= 0:
                logger.warning(f"Tax amount is zero or negative: {tax_amount}")
                return

            logger.info(
                f"Processing tax declaration event for company {company_id}: "
                f"{tax_amount} RUB, period {tax_period}, submission {submission_id}"
            )

            with SessionLocal() as db:
                if self._transaction_exists(db, company_id, submission_id):
                    logger.warning(
                        f"Transaction already exists for company {company_id} and submission {submission_id}"
                    )
                    return

                self._create_tax_entry(
                    db=db,
                    company_id=UUID(company_id),
                    tax_amount=tax_amount,
                    tax_period=tax_period,
                    submission_id=submission_id,
                )

        except Exception as e:
            logger.error(f"Error creating tax entry: {e}", exc_info=True)

    def _transaction_exists(self, db, company_id: str, submission_id: str) -> bool:
        """Проверить, существует ли проводка по налогу для данной компании и декларации"""
        from app.repositories.transaction_repository import TransactionRepository

        transaction_repo = TransactionRepository(db)

        existing = transaction_repo.find_by_description_contains(
            company_id=UUID(company_id),
            search_text=f"декл. {submission_id}",
        )

        return existing is not None

    def _create_tax_entry(
        self,
        db,
        company_id: UUID,
        tax_amount: Decimal,
        tax_period: str,
        submission_id: str,
    ) -> None:
        """Создать бухгалтерскую проводку по налогу"""
        from datetime import date

        from app.repositories.account_repository import AccountRepository
        from app.repositories.transaction_repository import TransactionRepository

        account_repo = AccountRepository(db)
        transaction_repo = TransactionRepository(db)

        # Счёт 99 "Прибыли и убытки" — дебет
        debit_account = account_repo.get_by_number(company_id, "99")

        # Счёт 68.12 "YCH" или 68 "Расчёты по налогам"
        credit_account = account_repo.get_by_number(company_id, "68.12")
        if not credit_account:
            credit_account = account_repo.get_by_number(company_id, "68")

        if not debit_account:
            logger.error(f"Account 99 not found for company {company_id}")
            return

        if not credit_account:
            logger.error(f"Account 68/68.12 not found for company {company_id}")
            return

        # Создаём проводку
        description = f"Начислен налог YCH за {tax_period} (декл. {submission_id})"

        transaction = transaction_repo.create(
            company_id=company_id,
            debit_account_id=debit_account.id,
            credit_account_id=credit_account.id,
            amount=tax_amount,
            transaction_date=date.today(),
            description=description,
        )

        # Обновляем балансы
        account_repo.update_balance(debit_account.id, tax_amount)
        account_repo.update_balance(credit_account.id, -tax_amount)

        logger.info(
            f"Created tax accrual transaction {transaction.id}: "
            f"Дт 99 Кт 68 = {tax_amount}"
        )

    def _consume_loop(self) -> None:
        """Цикл обработки"""
        logger.info("Starting tax declaration consumer")
        self._running = True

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

        logger.info("Tax declaration consumer stopped")

    def start(self) -> None:
        """Запустить consumer"""
        if self._running:
            return
        self._thread = threading.Thread(target=self._consume_loop, daemon=True)
        self._thread.start()
        logger.info("Tax declaration consumer started")

    def stop(self) -> None:
        """Остановить consumer"""
        self._running = False
        self.consumer.close()
        if self._thread:
            self._thread.join(timeout=5)
