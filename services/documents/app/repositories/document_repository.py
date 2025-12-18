"""Репозиторий для работы c документами"""

from datetime import date
from decimal import Decimal
from typing import Optional
from uuid import UUID

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.document import Document, DocumentStatus, DocumentType
from shared.utils.exceptions import NotFoundError


class DocumentRepository:
    """Репозиторий для CRUD операций c документами"""

    def __init__(self, db: Session):
        self.db = db

    def create(self, **kwargs) -> Document:
        """Создать новый документ"""
        document = Document(**kwargs)
        self.db.add(document)
        self.db.commit()
        self.db.refresh(document)
        return document

    def get_by_id(self, document_id: UUID) -> Optional[Document]:
        """Получить документ по ID"""
        return self.db.query(Document).filter(Document.id == document_id).first()

    def get_by_number(
        self,
        company_id: UUID,
        document_type: DocumentType,
        document_number: str,
    ) -> Optional[Document]:
        """Получить документ по номеру (в рамках компании и типа)"""
        return (
            self.db.query(Document)
            .filter(
                Document.company_id == company_id,
                Document.document_type == document_type,
                Document.document_number == document_number,
            )
            .first()
        )

    def get_list(
        self,
        company_id: UUID,
        skip: int = 0,
        limit: int = 100,
        document_type: Optional[DocumentType] = None,
        status: Optional[DocumentStatus] = None,
        counterparty_id: Optional[UUID] = None,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        is_incoming: Optional[bool] = None,
        min_amount: Optional[Decimal] = None,
        max_amount: Optional[Decimal] = None,
    ) -> tuple[list[Document], int]:
        """
        Получить список документов c фильтрацией.

        Returns:
            Кортеж (список документов, общее количество)
        """
        query = self.db.query(Document).filter(Document.company_id == company_id)

        # Применяем фильтры
        if document_type:
            query = query.filter(Document.document_type == document_type)
        if status:
            query = query.filter(Document.status == status)
        if counterparty_id:
            query = query.filter(Document.counterparty_id == counterparty_id)
        if date_from:
            query = query.filter(Document.document_date >= date_from)
        if date_to:
            query = query.filter(Document.document_date <= date_to)
        if is_incoming is not None:
            query = query.filter(Document.is_incoming == is_incoming)
        if min_amount is not None:
            query = query.filter(Document.amount >= min_amount)
        if max_amount is not None:
            query = query.filter(Document.amount <= max_amount)

        # Считаем общее количество
        total = query.count()

        # Получаем страницу результатов
        documents = (
            query.order_by(Document.document_date.desc(), Document.created_at.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )

        return documents, total

    def get_by_counterparty(
        self,
        company_id: UUID,
        counterparty_id: UUID,
        skip: int = 0,
        limit: int = 100,
    ) -> list[Document]:
        """Получить документы по контрагенту"""
        return (
            self.db.query(Document)
            .filter(
                Document.company_id == company_id,
                Document.counterparty_id == counterparty_id,
            )
            .order_by(Document.document_date.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )

    def update(self, document_id: UUID, **kwargs) -> Document:
        """Обновить документ"""
        document = self.get_by_id(document_id)
        if not document:
            raise NotFoundError("Document", str(document_id))

        for key, value in kwargs.items():
            if hasattr(document, key) and value is not None:
                setattr(document, key, value)

        self.db.commit()
        self.db.refresh(document)
        return document

    def update_status(self, document_id: UUID, status: DocumentStatus) -> Document:
        """Обновить статус документа"""
        document = self.get_by_id(document_id)
        if not document:
            raise NotFoundError("Document", str(document_id))

        document.status = status
        self.db.commit()
        self.db.refresh(document)
        return document

    def set_journal_entry(self, document_id: UUID, journal_entry_id: UUID) -> Document:
        """Привязать проводку к документу"""
        document = self.get_by_id(document_id)
        if not document:
            raise NotFoundError("Document", str(document_id))

        document.journal_entry_id = journal_entry_id
        document.status = DocumentStatus.POSTED
        self.db.commit()
        self.db.refresh(document)
        return document

    def delete(self, document_id: UUID) -> bool:
        """Удалить документ"""
        document = self.get_by_id(document_id)
        if not document:
            raise NotFoundError("Document", str(document_id))

        # Проверяем, можно ли удалить
        if document.status == DocumentStatus.POSTED:
            raise ValueError("Cannot delete posted document")

        self.db.delete(document)
        self.db.commit()
        return True

    def count_by_company(self, company_id: UUID) -> int:
        """Получить количество документов компании"""
        return (
            self.db.query(func.count(Document.id))
            .filter(Document.company_id == company_id)
            .scalar()
        )

    def get_next_number(
        self,
        company_id: UUID,
        document_type: DocumentType,
        prefix: str = "",
        year: Optional[int] = None,
    ) -> str:
        """
        Сгенерировать следующий номер документа.

        Формат: {PREFIX}-{YEAR}-{NUMBER}
        Например: INV-2024-0001
        """
        from datetime import datetime

        if year is None:
            year = datetime.now().year

        # Ищем максимальный номер за год
        pattern = f"{prefix}-{year}-%"

        last_doc = (
            self.db.query(Document)
            .filter(
                Document.company_id == company_id,
                Document.document_type == document_type,
                Document.document_number.like(pattern),
            )
            .order_by(Document.document_number.desc())
            .first()
        )

        if last_doc:
            # Извлекаем номер из последнего документа
            try:
                last_number = int(last_doc.document_number.split("-")[-1])
                next_number = last_number + 1
            except (ValueError, IndexError):
                next_number = 1
        else:
            next_number = 1

        return f"{prefix}-{year}-{next_number:04d}"
