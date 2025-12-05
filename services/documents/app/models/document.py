"""Модель документа"""

import enum
from uuid import uuid4

from sqlalchemy import (
    Boolean,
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


class DocumentType(str, enum.Enum):
    """Типы документов"""

    INVOICE = "invoice"  # Счёт на оплату
    BILL = "bill"  # Счёт-фактура
    ACT = "act"  # Акт выполненных работ
    WAYBILL = "waybill"  # Товарная накладная
    PAYMENT_ORDER = "payment_order"  # Платёжное поручение
    CONTRACT = "contract"  # Договор
    RECEIPT = "receipt"  # Кассовый чек / квитанция
    CREDIT_NOTE = "credit_note"  # Кредит-нота (возврат)
    DEBIT_NOTE = "debit_note"  # Дебет-нота
    OTHER = "other"  # Прочее


class DocumentStatus(str, enum.Enum):
    """Статусы документа"""

    DRAFT = "draft"  # Черновик
    PENDING = "pending"  # Ожидает обработки
    APPROVED = "approved"  # Утверждён
    POSTED = "posted"  # Проведён (создана проводка)
    CANCELLED = "cancelled"  # Отменён
    ARCHIVED = "archived"  # B архиве


class Document(Base):
    """
    Модель документа.

    Документ — это основание для бухгалтерской проводки.
    Каждый документ принадлежит компании и может быть связан c контрагентом.
    """

    __tablename__ = "documents"

    # Первичный ключ
    id = Column(
        PGUUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        doc="Уникальный идентификатор документа",
    )

    # Связь c компанией
    company_id = Column(
        PGUUID(as_uuid=True),
        nullable=False,
        index=True,
        doc="ID компании-владельца документа",
    )

    # Тип и номер документа
    document_type = Column(
        Enum(DocumentType),
        nullable=False,
        index=True,
        doc="Тип документа",
    )

    document_number = Column(
        String(50),
        nullable=False,
        doc="Номер документа",
    )

    document_date = Column(
        Date,
        nullable=False,
        index=True,
        doc="Дата документа",
    )

    # Контрагент (опционально)
    counterparty_id = Column(
        PGUUID(as_uuid=True),
        nullable=True,
        index=True,
        doc="ID контрагента",
    )

    counterparty_name = Column(
        String(255),
        nullable=True,
        doc="Наименование контрагента (денормализация для удобства)",
    )

    # Суммы
    amount = Column(
        Numeric(precision=15, scale=2),
        nullable=True,
        doc="Сумма документа",
    )

    currency = Column(
        String(3),
        default="RUB",
        nullable=False,
        doc="Валюта (ISO 4217)",
    )

    vat_amount = Column(
        Numeric(precision=15, scale=2),
        nullable=True,
        doc="Сумма НДС",
    )

    # Описание
    description = Column(
        Text,
        nullable=True,
        doc="Описание / назначение документа",
    )

    notes = Column(
        Text,
        nullable=True,
        doc="Примечания",
    )

    # Статус
    status = Column(
        Enum(DocumentStatus),
        default=DocumentStatus.DRAFT,
        nullable=False,
        index=True,
        doc="Статус документа",
    )

    # Связь c проводкой (опционально, заполняется после проведения)
    journal_entry_id = Column(
        PGUUID(as_uuid=True),
        nullable=True,
        doc="ID связанной бухгалтерской проводки",
    )

    # Флаги
    is_incoming = Column(
        Boolean,
        default=True,
        nullable=False,
        doc="True = входящий документ, False = исходящий",
    )

    # Аудит
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        doc="Дата создания записи",
    )

    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
        doc="Дата последнего обновления",
    )

    created_by = Column(
        PGUUID(as_uuid=True),
        nullable=True,
        doc="ID пользователя, создавшего документ",
    )

    # Индексы для частых запросов
    __table_args__ = (
        # Уникальность номера документа в рамках компании и типа
        Index(
            "ix_documents_company_type_number",
            "company_id",
            "document_type",
            "document_number",
            unique=True,
        ),
        # Поиск по дате в рамках компании
        Index(
            "ix_documents_company_date",
            "company_id",
            "document_date",
        ),
        # Поиск по контрагенту
        Index(
            "ix_documents_counterparty",
            "counterparty_id",
            "document_date",
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<Document(id={self.id}, type={self.document_type.value}, "
            f"number={self.document_number}, status={self.status.value})>"
        )

    @property
    def is_editable(self) -> bool:
        """Можно ли редактировать документ"""
        return self.status in (DocumentStatus.DRAFT, DocumentStatus.PENDING)

    @property
    def is_posted(self) -> bool:
        """Проведён ли документ"""
        return self.status == DocumentStatus.POSTED
