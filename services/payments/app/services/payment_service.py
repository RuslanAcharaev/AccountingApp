"""Сервис для работы c платежами"""

from datetime import date
from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.payment import Payment, PaymentMethod, PaymentStatus, PaymentType
from app.repositories.payment_repository import PaymentRepository
from app.schemas.payment import (
    PaymentCreate,
    PaymentResponse,
    PaymentUpdate,
)
from shared.clients.users_client import UsersClient
from shared.models.events import PaymentCompletedEvent, PaymentCreatedEvent
from shared.utils.exceptions import NotFoundError, ValidationError
from shared.utils.kafka_producer import send_event
from shared.utils.logger import get_logger

logger = get_logger(__name__)

PAYMENTS_TOPIC = "payments"
PAYMENTS_COMPLETED_TOPIC = "payments_completed"


class PaymentService:
    """Сервис для бизнес-логики работы c платежами"""

    def __init__(
        self,
        db: Session,
        users_client: UsersClient | None = None,
    ):
        self.repository = PaymentRepository(db)
        self.users_client = users_client or UsersClient()

    def create_payment(self, data: PaymentCreate) -> PaymentResponse:
        """
        Создать новый платёж.

        Args:
            data: Данные для создания платежа

        Returns:
            Созданный платёж
        """
        # Валидируем компанию
        try:
            self.users_client.validate_company(data.company_id)
        except Exception as e:
            if isinstance(e, (ValidationError, NotFoundError)):
                raise
            raise ValidationError(
                f"Failed to validate company: {e!s}",
                field="company_id",
            ) from e

        # Проверяем уникальность номера
        existing = self.repository.get_by_number(
            company_id=data.company_id,
            payment_number=data.payment_number,
        )
        if existing:
            raise ValidationError(
                f"Payment with number '{data.payment_number}' already exists",
                field="payment_number",
            )

        # Создаём платёж
        payment = self.repository.create(**data.model_dump())

        logger.info(
            f"Created payment {payment.id}: "
            f"{payment.payment_type.value} #{payment.payment_number} "
            f"for {payment.amount} {payment.currency}"
        )

        # Отправляем событие для обработки банком
        self._publish_payment_created(payment)

        return PaymentResponse.model_validate(payment)

    def create_payment_with_auto_number(
        self,
        data: PaymentCreate,
    ) -> PaymentResponse:
        """Создать платёж c автоматической нумерацией"""
        # Валидируем компанию
        try:
            self.users_client.validate_company(data.company_id)
        except Exception as e:
            if isinstance(e, (ValidationError, NotFoundError)):
                raise
            raise ValidationError(
                f"Failed to validate company: {e!s}",
                field="company_id",
            ) from e

        # Генерируем номер
        data.payment_number = self.repository.get_next_number(
            company_id=data.company_id,
            payment_type=data.payment_type,
        )

        return self.create_payment(data)

    def get_payment(self, payment_id: UUID) -> PaymentResponse:
        """Получить платёж по ID"""
        payment = self.repository.get_by_id(payment_id)
        if not payment:
            raise NotFoundError("Payment", str(payment_id))
        return PaymentResponse.model_validate(payment)

    def get_payments(
        self,
        company_id: UUID,
        skip: int = 0,
        limit: int = 100,
        payment_type: Optional[PaymentType] = None,
        status: Optional[PaymentStatus] = None,
        payment_method: Optional[PaymentMethod] = None,
        counterparty_id: Optional[UUID] = None,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
    ) -> tuple[list[PaymentResponse], int]:
        """Получить список платежей компании"""
        payments, total = self.repository.get_list(
            company_id=company_id,
            skip=skip,
            limit=limit,
            payment_type=payment_type,
            status=status,
            payment_method=payment_method,
            counterparty_id=counterparty_id,
            date_from=date_from,
            date_to=date_to,
        )
        return (
            [PaymentResponse.model_validate(p) for p in payments],
            total,
        )

    def update_payment(
        self,
        payment_id: UUID,
        data: PaymentUpdate,
    ) -> PaymentResponse:
        """Обновить платёж"""
        payment = self.repository.get_by_id(payment_id)
        if not payment:
            raise NotFoundError("Payment", str(payment_id))

        if not payment.is_editable:
            raise ValidationError(
                f"Payment in status '{payment.status.value}' cannot be edited",
                field="status",
            )

        # Если меняется номер, проверяем уникальность
        new_number = data.payment_number
        if new_number and new_number != payment.payment_number:
            existing = self.repository.get_by_number(
                company_id=payment.company_id,
                payment_number=new_number,
            )
            if existing:
                raise ValidationError(
                    f"Payment with number '{new_number}' already exists",
                    field="payment_number",
                )

        updated = self.repository.update(
            payment_id,
            **data.model_dump(exclude_unset=True),
        )

        logger.info(f"Updated payment {payment_id}")
        return PaymentResponse.model_validate(updated)

    def change_status(
        self,
        payment_id: UUID,
        new_status: PaymentStatus,
    ) -> PaymentResponse:
        """Изменить статус платежа"""
        payment = self.repository.get_by_id(payment_id)
        if not payment:
            raise NotFoundError("Payment", str(payment_id))

        # Правила переходов
        allowed_transitions = {
            PaymentStatus.PENDING: [
                PaymentStatus.PROCESSING,
                PaymentStatus.COMPLETED,
                PaymentStatus.FAILED,
                PaymentStatus.CANCELLED,
            ],
            PaymentStatus.PROCESSING: [
                PaymentStatus.COMPLETED,
                PaymentStatus.FAILED,
                PaymentStatus.CANCELLED,
            ],
            PaymentStatus.COMPLETED: [],
            PaymentStatus.FAILED: [
                PaymentStatus.PENDING,  # Повторная попытка
                PaymentStatus.CANCELLED,
            ],
            PaymentStatus.CANCELLED: [],  # Финальный статус
        }

        current_status = payment.status
        if new_status not in allowed_transitions.get(current_status, []):
            raise ValidationError(
                f"Cannot change status from '{current_status.value}' "
                f"to '{new_status.value}'",
                field="status",
            )

        updated = self.repository.update_status(payment_id, new_status)

        logger.info(
            f"Payment {payment_id} status changed: "
            f"{current_status.value} -> {new_status.value}"
        )

        # Если платёж проведён — отправляем событие в Kafka
        if new_status == PaymentStatus.COMPLETED:
            self._publish_payment_completed(updated)

        return PaymentResponse.model_validate(updated)

    def _publish_payment_created(self, payment: Payment) -> None:
        """Отправить событие o созданном платеже (для банка)"""
        try:
            event = PaymentCreatedEvent(
                payment_id=payment.id,
                company_id=payment.company_id,
                payment_type=payment.payment_type.value,
                payment_method=payment.payment_method.value,
                amount=payment.amount,
                currency=payment.currency,
                payment_date=payment.payment_date.isoformat(),
                description=payment.description,
                counterparty_id=payment.counterparty_id,
                counterparty_name=payment.counterparty_name,
                recipient_account=payment.bank_account,
                recipient_bank=payment.bank_name,
                source_service="payments-service",
            )

            success = send_event(
                event=event,
                topic=PAYMENTS_TOPIC,
                key=str(payment.company_id),
            )

            if success:
                logger.info(f"Published PaymentCreated event for payment {payment.id}")
            else:
                logger.error("Failed to publish PaymentCreated event")

        except Exception as e:
            logger.error(f"Error publishing payment event: {e}")

    def _publish_payment_completed(self, payment: Payment) -> None:
        """Отправить событие o проведённом платеже"""
        try:
            event = PaymentCompletedEvent(
                payment_id=payment.id,
                company_id=payment.company_id,
                payment_type=payment.payment_type.value,
                payment_method=payment.payment_method.value,
                amount=payment.amount,
                currency=payment.currency,
                payment_date=payment.payment_date.isoformat(),
                description=payment.description,
                counterparty_id=payment.counterparty_id,
                counterparty_name=payment.counterparty_name,
                document_id=payment.document_id,
                source_service="payments-service",
            )

            success = send_event(
                event=event,
                topic=PAYMENTS_COMPLETED_TOPIC,
                key=str(payment.company_id),
            )

            if success:
                logger.info(
                    f"Published PaymentCompleted event for payment {payment.id}"
                )
            else:
                logger.error(
                    f"Failed to publish PaymentCompleted event for payment {payment.id}"
                )

        except Exception as e:
            logger.error(
                f"Error publishing payment event: {e}. Payment input data: {payment}",
                exc_info=True,
            )

    def complete_payment(self, payment_id: UUID) -> PaymentResponse:
        """Провести платёж"""
        return self.change_status(payment_id, PaymentStatus.COMPLETED)

    def cancel_payment(self, payment_id: UUID) -> PaymentResponse:
        """Отменить платёж"""
        return self.change_status(payment_id, PaymentStatus.CANCELLED)

    def delete_payment(self, payment_id: UUID) -> bool:
        """Удалить платёж"""
        payment = self.repository.get_by_id(payment_id)
        if not payment:
            raise NotFoundError("Payment", str(payment_id))

        if payment.is_completed:
            raise ValidationError(
                "Completed payment cannot be deleted",
                field="status",
            )

        result = self.repository.delete(payment_id)
        logger.info(f"Deleted payment {payment_id}")
        return result

    def get_totals(
        self,
        company_id: UUID,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
    ) -> dict:
        """Получить итоги по платежам"""
        incoming = self.repository.get_total_by_type(
            company_id=company_id,
            payment_type=PaymentType.INCOMING,
            date_from=date_from,
            date_to=date_to,
        )
        outgoing = self.repository.get_total_by_type(
            company_id=company_id,
            payment_type=PaymentType.OUTGOING,
            date_from=date_from,
            date_to=date_to,
        )

        return {
            "incoming": str(incoming),
            "outgoing": str(outgoing),
            "balance": str(incoming - outgoing),
            "date_from": date_from.isoformat() if date_from else None,
            "date_to": date_to.isoformat() if date_to else None,
        }

    def get_next_payment_number(
        self,
        company_id: UUID,
        payment_type: PaymentType,
    ) -> str:
        """Получить следующий номер платежа для предпросмотра"""
        return self.repository.get_next_number(
            company_id=company_id,
            payment_type=payment_type,
        )

    def set_transaction_id(
        self,
        payment_id: UUID,
        transaction_id: UUID,
    ) -> PaymentResponse:
        """Установить ID проводки для платежа (вызывается из consumer)"""
        payment = self.repository.set_transaction(payment_id, transaction_id)
        logger.info(f"Payment {payment_id} linked to transaction {transaction_id}")
        return PaymentResponse.model_validate(payment)
