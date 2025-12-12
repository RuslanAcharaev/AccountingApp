# services/reports/app/models/report.py
"""Модель отчета"""

import enum
from uuid import uuid4

from sqlalchemy import (
    Column,
    DateTime,
    Enum,
    Index,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID

from shared.database.base import Base


class ReportType(str, enum.Enum):
    """Типы отчетов"""

    # Основные бухгалтерские отчеты
    TRIAL_BALANCE = "trial_balance"  # Оборотно-сальдовая ведомость
    BALANCE_SHEET = "balance_sheet"  # Бухгалтерский баланс
    INCOME_STATEMENT = "income_statement"  # Отчет o прибылях и убытках

    # Аналитические отчеты
    ACCOUNT_STATEMENT = "account_statement"  # Карточка счета

    # Налоговые отчеты
    TAX_DECLARATION = "tax_declaration"  # Налоговая декларация


class ReportStatus(str, enum.Enum):
    """Статусы отчета"""

    PENDING = "pending"  # Ожидает генерации
    PROCESSING = "processing"  # Генерируется
    COMPLETED = "completed"  # Готов
    FAILED = "failed"  # Ошибка генерации

    SUBMITTED = "submitted"  # Отправлена в ФНС
    ACCEPTED = "accepted"  # Принята ФНС
    REJECTED = "rejected"  # Отклонена ФНС


class Report(Base):
    """
    Модель отчета.

    Хранит метаданные и результаты сгенерированных отчетов.
    """

    __tablename__ = "reports"

    # Первичный ключ
    id = Column(
        PGUUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        doc="Уникальный идентификатор отчета",
    )

    # Связь c компанией
    company_id = Column(
        PGUUID(as_uuid=True),
        nullable=False,
        index=True,
        doc="ID компании",
    )

    # Тип и название
    report_type = Column(
        Enum(ReportType),
        nullable=False,
        index=True,
        doc="Тип отчета",
    )

    name = Column(
        String(255),
        nullable=False,
        doc="Название отчета",
    )

    # Параметры запроса (период, фильтры и т.д.)
    period_from = Column(
        DateTime(timezone=True),
        nullable=False,
        doc="Дата начала периода",
    )
    period_to = Column(
        DateTime(timezone=True),
        nullable=False,
        doc="Дата окончания периода",
    )

    # Результат
    result_data = Column(
        JSONB,
        nullable=True,
        doc="Данные отчета",
    )

    # Статус
    status = Column(
        Enum(ReportStatus),
        default=ReportStatus.PENDING,
        nullable=False,
        index=True,
        doc="Статус генерации",
    )

    error_message = Column(
        Text,
        nullable=True,
        doc="Сообщение o6 ошибке (если status=failed)",
    )

    fns_submission_id = Column(
        String(100),
        nullable=True,
        index=True,
        doc="ID отправки в ФНС",
    )

    celery_task_id = Column(
        String(100),
        nullable=True,
        doc="ID задачи Celery",
    )

    # Аудит
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        doc="Дата создания запроса",
    )

    updated_at = Column(
        DateTime(timezone=True),
        nullable=True,
        onupdate=func.now(),
        doc="Дата обновления",
    )

    # Индексы
    __table_args__ = (
        Index(
            "ix_reports_company_type",
            "company_id",
            "report_type",
        ),
        Index(
            "ix_reports_company_created",
            "company_id",
            "created_at",
        ),
        Index(
            "ix_reports_fns_pending",
            "fns_submission_id",
            "status",
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<Report(id={self.id}, type={self.report_type.value}, "
            f"status={self.status.value})>"
        )

    @property
    def is_ready(self) -> bool:
        """Готов ли отчет"""
        return self.status == ReportStatus.COMPLETED

    @property
    def has_error(self) -> bool:
        """Есть ли ошибка"""
        return self.status == ReportStatus.FAILED

    @property
    def is_tax_declaration(self) -> bool:
        return self.report_type == ReportType.TAX_DECLARATION

    @property
    def is_awaiting_fns(self) -> bool:
        """Ожидает ответа от ФНС"""
        return (
            self.is_tax_declaration
            and self.fns_submission_id is not None
            and self.status == ReportStatus.SUBMITTED
        )
