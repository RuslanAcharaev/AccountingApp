"""Репозиторий для работы c платежами"""

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Optional
from uuid import UUID

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.payment import Payment, PaymentMethod, PaymentStatus, PaymentType
from shared.utils.exceptions import NotFoundError


class PaymentRepository:
    """Репозиторий для CRUD операций c платежами"""

    def __init__(self, db: Session):
        self.db = db

    def create(self, **kwargs) -> Payment:
        """Создать новый платёж"""
        payment = Payment(**kwargs)
        self.db.add(payment)
        self.db.commit()
        self.db.refresh(payment)
        return payment

    def get_by_id(self, payment_id: UUID) -> Optional[Payment]:
        """Получить платёж по ID"""
        return self.db.query(Payment).filter(Payment.id == payment_id).first()

    def get_by_number(
        self,
        company_id: UUID,
        payment_number: str,
    ) -> Optional[Payment]:
        """Получить платёж по номеру"""
        return (
            self.db.query(Payment)
            .filter(
                Payment.company_id == company_id,
                Payment.payment_number == payment_number,
            )
            .first()
        )

    def get_list(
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
    ) -> tuple[list[Payment], int]:
        """Получить список платежей c фильтрацией"""
        query = self.db.query(Payment).filter(Payment.company_id == company_id)

        if payment_type:
            query = query.filter(Payment.payment_type == payment_type)
        if status:
            query = query.filter(Payment.status == status)
        if payment_method:
            query = query.filter(Payment.payment_method == payment_method)
        if counterparty_id:
            query = query.filter(Payment.counterparty_id == counterparty_id)
        if date_from:
            query = query.filter(Payment.payment_date >= date_from)
        if date_to:
            query = query.filter(Payment.payment_date <= date_to)

        total = query.count()
        payments = (
            query.order_by(Payment.payment_date.desc(), Payment.created_at.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )

        return payments, total

    def get_by_document(self, document_id: UUID) -> list[Payment]:
        """Получить платежи по документу"""
        return (
            self.db.query(Payment)
            .filter(Payment.document_id == document_id)
            .order_by(Payment.payment_date.desc())
            .all()
        )

    def update(self, payment_id: UUID, **kwargs) -> Payment:
        """Обновить платёж"""
        payment = self.get_by_id(payment_id)
        if not payment:
            raise NotFoundError("Payment", str(payment_id))

        for key, value in kwargs.items():
            if hasattr(payment, key) and value is not None:
                setattr(payment, key, value)

        self.db.commit()
        self.db.refresh(payment)
        return payment

    def update_status(
        self,
        payment_id: UUID,
        status: PaymentStatus,
        error_message: Optional[str] = None,
    ) -> Payment:
        """Обновить статус платежа"""
        payment = self.get_by_id(payment_id)
        if not payment:
            raise NotFoundError("Payment", str(payment_id))

        payment.status = status
        if error_message:
            payment.error_message = error_message
        if status == PaymentStatus.COMPLETED:
            payment.completed_at = datetime.now(UTC)

        self.db.commit()
        self.db.refresh(payment)
        return payment

    def set_transaction(
        self,
        payment_id: UUID,
        transaction_id: UUID,
    ) -> Payment:
        """Привязать проводку к платежу"""
        payment = self.get_by_id(payment_id)
        if not payment:
            raise NotFoundError("Payment", str(payment_id))

        payment.transaction_id = transaction_id
        self.db.commit()
        self.db.refresh(payment)
        return payment

    def delete(self, payment_id: UUID) -> bool:
        """Удалить платёж"""
        payment = self.get_by_id(payment_id)
        if not payment:
            raise NotFoundError("Payment", str(payment_id))

        if payment.is_completed:
            raise ValueError("Cannot delete completed payment")

        self.db.delete(payment)
        self.db.commit()
        return True

    def get_total_by_type(
        self,
        company_id: UUID,
        payment_type: PaymentType,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
    ) -> Decimal:
        """Получить общую сумму платежей по типу"""
        query = self.db.query(func.sum(Payment.amount)).filter(
            Payment.company_id == company_id,
            Payment.payment_type == payment_type,
            Payment.status == PaymentStatus.COMPLETED,
        )

        if date_from:
            query = query.filter(Payment.payment_date >= date_from)
        if date_to:
            query = query.filter(Payment.payment_date <= date_to)

        result = query.scalar()
        return Decimal(str(result)) if result else Decimal("0")

    def get_next_number(
        self,
        company_id: UUID,
        payment_type: PaymentType,
        prefix: str = "PAY",
        year: Optional[int] = None,
    ) -> str:
        """Сгенерировать следующий номер платежа"""
        from datetime import datetime

        if year is None:
            year = datetime.now().year

        type_prefix = "IN" if payment_type == PaymentType.INCOMING else "OUT"
        pattern = f"{prefix}-{type_prefix}-{year}-%"

        last_payment = (
            self.db.query(Payment)
            .filter(
                Payment.company_id == company_id,
                Payment.payment_number.like(pattern),
            )
            .order_by(Payment.payment_number.desc())
            .first()
        )

        if last_payment:
            try:
                last_number = int(last_payment.payment_number.split("-")[-1])
                next_number = last_number + 1
            except (ValueError, IndexError):
                next_number = 1
        else:
            next_number = 1

        return f"{prefix}-{type_prefix}-{year}-{next_number:04d}"
