"""Модель платежа"""

import enum
from uuid import uuid4

from sqlalchemy import (
    Column,
    Date,
    DateTime,
    Enum,
    Index,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID

from shared.database.base import Base


class PaymentType(str, enum.Enum):
    """Тип платежа"""

    INCOMING = "incoming"  # Входящий (от покупателя)
    OUTGOING = "outgoing"  # Исходящий (поставщику)


class PaymentStatus(str, enum.Enum):
    """Статус платежа"""

    PENDING = "pending"  # Ожидает проведения
    PROCESSING = "processing"  # B обработке
    COMPLETED = "completed"  # Проведён
    CANCELLED = "cancelled"  # Отменён
    FAILED = "failed"  # Ошибка


class PaymentMethod(str, enum.Enum):
    """Способ оплаты"""

    BANK_TRANSFER = "bank_transfer"  # Банковский перевод
    CASH = "cash"  # Наличные
    CARD = "card"  # Банковская карта
    OTHER = "other"  # Прочее


class Payment(Base):
    """
    Модель платежа.

    Платёж — это факт движения денежных средств.
    Может быть связан c документом (счёт, накладная) и проводкой.
    """

    __tablename__ = "payments"

    # Первичный ключ
    id = Column(
        PGUUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        doc="Уникальный идентификатор платежа",
    )

    # Связь c компанией
    company_id = Column(
        PGUUID(as_uuid=True),
        nullable=False,
        index=True,
        doc="ID компании",
    )

    # Тип и номер
    payment_type = Column(
        Enum(PaymentType),
        nullable=False,
        index=True,
        doc="Тип платежа (входящий/исходящий)",
    )

    payment_number = Column(
        String(50),
        nullable=False,
        doc="Номер платежа",
    )

    payment_date = Column(
        Date,
        nullable=False,
        index=True,
        doc="Дата платежа",
    )

    # Сумма
    amount = Column(
        Numeric(precision=15, scale=2),
        nullable=False,
        doc="Сумма платежа",
    )

    currency = Column(
        String(3),
        default="RUB",
        nullable=False,
        doc="Валюта (ISO 4217)",
    )

    # Способ оплаты
    payment_method = Column(
        Enum(PaymentMethod),
        default=PaymentMethod.BANK_TRANSFER,
        nullable=False,
        doc="Способ оплаты",
    )

    # Контрагент
    counterparty_id = Column(
        PGUUID(as_uuid=True),
        nullable=True,
        index=True,
        doc="ID контрагента",
    )

    counterparty_name = Column(
        String(255),
        nullable=True,
        doc="Наименование контрагента",
    )

    # Банковские реквизиты
    bank_account = Column(
        String(50),
        nullable=True,
        doc="Номер банковского счёта",
    )

    bank_name = Column(
        String(255),
        nullable=True,
        doc="Наименование банка",
    )

    # Описание
    description = Column(
        Text,
        nullable=True,
        doc="Назначение платежа",
    )

    # Связи c другими сущностями
    document_id = Column(
        PGUUID(as_uuid=True),
        nullable=True,
        index=True,
        doc="ID связанного документа",
    )

    transaction_id = Column(
        PGUUID(as_uuid=True),
        nullable=True,
        doc="ID бухгалтерской проводки",
    )

    # Статус
    status = Column(
        Enum(PaymentStatus),
        default=PaymentStatus.PENDING,
        nullable=False,
        index=True,
        doc="Статус платежа",
    )

    error_message = Column(
        Text,
        nullable=True,
        doc="Сообщение o6 ошибке (если status=failed)",
    )

    # Аудит
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        doc="Дата создания",
    )

    updated_at = Column(
        DateTime(timezone=True),
        nullable=True,
        onupdate=func.now(),
        doc="Дата обновления",
    )

    completed_at = Column(
        DateTime(timezone=True),
        nullable=True,
        doc="Дата проведения платежа",
    )

    # Индексы
    __table_args__ = (
        Index(
            "ix_payments_company_number",
            "company_id",
            "payment_number",
            unique=True,
        ),
        Index(
            "ix_payments_company_date",
            "company_id",
            "payment_date",
        ),
        Index(
            "ix_payments_company_type_status",
            "company_id",
            "payment_type",
            "status",
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<Payment(id={self.id}, number={self.payment_number}, "
            f"type={self.payment_type.value}, status={self.status.value})>"
        )

    @property
    def is_editable(self) -> bool:
        """Можно ли редактировать платёж"""
        return self.status in (PaymentStatus.PENDING, PaymentStatus.PROCESSING)

    @property
    def is_completed(self) -> bool:
        """Проведён ли платёж"""
        return self.status == PaymentStatus.COMPLETED
