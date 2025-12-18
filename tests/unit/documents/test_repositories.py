"""
Тесты репозитория documents сервиса.
"""

from datetime import date, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from app.models.document import DocumentStatus, DocumentType
from app.repositories.document_repository import DocumentRepository

from shared.utils.exceptions import NotFoundError


class TestDocumentRepositoryCreate:
    """Тесты создания документа"""

    def test_create_document(self, db_session, sample_document_data):
        """Создание документа"""
        repo = DocumentRepository(db_session)

        document = repo.create(**sample_document_data)

        assert document.id is not None
        assert document.document_number == sample_document_data["document_number"]
        assert document.document_type == sample_document_data["document_type"]
        assert document.status == DocumentStatus.DRAFT

    def test_create_document_with_counterparty(
        self, db_session, sample_document_with_counterparty
    ):
        """Создание документа c контрагентом"""
        repo = DocumentRepository(db_session)

        document = repo.create(**sample_document_with_counterparty)

        assert document.counterparty_id is not None
        assert document.counterparty_name == "OOO Поставщик"


class TestDocumentRepositoryGet:
    """Тесты получения документов"""

    def test_get_by_id(self, db_session, sample_document_data):
        """Получение документа по ID"""
        repo = DocumentRepository(db_session)

        created = repo.create(**sample_document_data)
        found = repo.get_by_id(created.id)

        assert found is not None
        assert found.id == created.id

    def test_get_by_id_not_found(self, db_session):
        """Несуществующий документ — None"""
        repo = DocumentRepository(db_session)

        result = repo.get_by_id(uuid4())

        assert result is None

    def test_get_by_number(self, db_session, sample_document_data):
        """Получение документа по номеру"""
        repo = DocumentRepository(db_session)

        created = repo.create(**sample_document_data)
        found = repo.get_by_number(
            company_id=sample_document_data["company_id"],
            document_type=sample_document_data["document_type"],
            document_number=sample_document_data["document_number"],
        )

        assert found is not None
        assert found.id == created.id

    def test_get_by_number_different_type(self, db_session, sample_document_data):
        """Документы c одинаковым номером но разным типом — разные"""
        repo = DocumentRepository(db_session)

        # Создаём INVOICE
        repo.create(**sample_document_data)

        # Ищем как BILL — не найдём
        found = repo.get_by_number(
            company_id=sample_document_data["company_id"],
            document_type=DocumentType.BILL,  # Другой тип
            document_number=sample_document_data["document_number"],
        )

        assert found is None


class TestDocumentRepositoryList:
    """Тесты списка документов"""

    def test_get_list_basic(self, db_session, sample_company_id):
        """Получение списка документов"""
        repo = DocumentRepository(db_session)

        # Создаём несколько документов
        for i in range(5):
            repo.create(
                company_id=sample_company_id,
                document_type=DocumentType.INVOICE,
                document_number=f"INV-{i:04d}",
                document_date=date.today(),
                status=DocumentStatus.DRAFT,
            )

        documents, total = repo.get_list(sample_company_id)

        assert len(documents) == 5
        assert total == 5

    def test_get_list_pagination(self, db_session, sample_company_id):
        """Пагинация списка"""
        repo = DocumentRepository(db_session)

        for i in range(10):
            repo.create(
                company_id=sample_company_id,
                document_type=DocumentType.INVOICE,
                document_number=f"INV-{i:04d}",
                document_date=date.today(),
                status=DocumentStatus.DRAFT,
            )

        page1, total = repo.get_list(sample_company_id, skip=0, limit=3)
        page2, _ = repo.get_list(sample_company_id, skip=3, limit=3)

        assert len(page1) == 3
        assert len(page2) == 3
        assert total == 10

    def test_get_list_filter_by_type(self, db_session, sample_company_id):
        """Фильтр по типу документа"""
        repo = DocumentRepository(db_session)

        # INVOICE
        for i in range(3):
            repo.create(
                company_id=sample_company_id,
                document_type=DocumentType.INVOICE,
                document_number=f"INV-{i:04d}",
                document_date=date.today(),
                status=DocumentStatus.DRAFT,
            )

        # BILL
        for i in range(2):
            repo.create(
                company_id=sample_company_id,
                document_type=DocumentType.BILL,
                document_number=f"BILL-{i:04d}",
                document_date=date.today(),
                status=DocumentStatus.DRAFT,
            )

        invoices, total = repo.get_list(
            sample_company_id,
            document_type=DocumentType.INVOICE,
        )

        assert len(invoices) == 3
        assert total == 3

    def test_get_list_filter_by_status(self, db_session, sample_company_id):
        """Фильтр по статусу"""
        repo = DocumentRepository(db_session)

        # DRAFT
        repo.create(
            company_id=sample_company_id,
            document_type=DocumentType.INVOICE,
            document_number="INV-001",
            document_date=date.today(),
            status=DocumentStatus.DRAFT,
        )

        # APPROVED
        repo.create(
            company_id=sample_company_id,
            document_type=DocumentType.INVOICE,
            document_number="INV-002",
            document_date=date.today(),
            status=DocumentStatus.APPROVED,
        )
        repo.create(
            company_id=sample_company_id,
            document_type=DocumentType.INVOICE,
            document_number="INV-003",
            document_date=date.today(),
            status=DocumentStatus.APPROVED,
        )

        approved, total = repo.get_list(
            sample_company_id,
            status=DocumentStatus.APPROVED,
        )

        assert len(approved) == 2
        assert total == 2

    def test_get_list_filter_by_date_range(self, db_session, sample_company_id):
        """Фильтр по диапазону дат"""
        repo = DocumentRepository(db_session)

        today = date.today()
        yesterday = today - timedelta(days=1)
        last_week = today - timedelta(days=7)

        # Документы за разные даты
        repo.create(
            company_id=sample_company_id,
            document_type=DocumentType.INVOICE,
            document_number="INV-TODAY",
            document_date=today,
            status=DocumentStatus.DRAFT,
        )
        repo.create(
            company_id=sample_company_id,
            document_type=DocumentType.INVOICE,
            document_number="INV-YESTERDAY",
            document_date=yesterday,
            status=DocumentStatus.DRAFT,
        )
        repo.create(
            company_id=sample_company_id,
            document_type=DocumentType.INVOICE,
            document_number="INV-LAST-WEEK",
            document_date=last_week,
            status=DocumentStatus.DRAFT,
        )

        # Только за последние 3 дня
        recent, total = repo.get_list(
            sample_company_id,
            date_from=today - timedelta(days=3),
        )

        assert total == 2  # today и yesterday

    def test_get_list_filter_by_amount(self, db_session, sample_company_id):
        """Фильтр по сумме"""
        repo = DocumentRepository(db_session)

        repo.create(
            company_id=sample_company_id,
            document_type=DocumentType.INVOICE,
            document_number="INV-SMALL",
            document_date=date.today(),
            amount=Decimal("1000.00"),
            status=DocumentStatus.DRAFT,
        )
        repo.create(
            company_id=sample_company_id,
            document_type=DocumentType.INVOICE,
            document_number="INV-MEDIUM",
            document_date=date.today(),
            amount=Decimal("5000.00"),
            status=DocumentStatus.DRAFT,
        )
        repo.create(
            company_id=sample_company_id,
            document_type=DocumentType.INVOICE,
            document_number="INV-LARGE",
            document_date=date.today(),
            amount=Decimal("20000.00"),
            status=DocumentStatus.DRAFT,
        )

        # Средние документы
        medium, total = repo.get_list(
            sample_company_id,
            min_amount=Decimal("3000.00"),
            max_amount=Decimal("10000.00"),
        )

        assert total == 1
        assert medium[0].document_number == "INV-MEDIUM"


class TestDocumentRepositoryUpdate:
    """Тесты обновления документа"""

    def test_update_document(self, db_session, sample_document_data):
        """Обновление документа"""
        repo = DocumentRepository(db_session)

        document = repo.create(**sample_document_data)
        updated = repo.update(
            document.id,
            document_number="INV-UPDATED",
            amount=Decimal("20000.00"),
        )

        assert updated.document_number == "INV-UPDATED"
        assert updated.amount == Decimal("20000.00")

    def test_update_status(self, db_session, sample_document_data):
        """Обновление статуса"""
        repo = DocumentRepository(db_session)

        document = repo.create(**sample_document_data)
        assert document.status == DocumentStatus.DRAFT

        updated = repo.update_status(document.id, DocumentStatus.APPROVED)

        assert updated.status == DocumentStatus.APPROVED

    def test_set_journal_entry(self, db_session, sample_document_data):
        """Привязка проводки"""
        repo = DocumentRepository(db_session)

        document = repo.create(**sample_document_data)
        journal_entry_id = uuid4()

        updated = repo.set_journal_entry(document.id, journal_entry_id)

        assert updated.journal_entry_id == journal_entry_id
        assert updated.status == DocumentStatus.POSTED


class TestDocumentRepositoryDelete:
    """Тесты удаления документа"""

    def test_delete_draft_document(self, db_session, sample_document_data):
        """Удаление черновика"""
        repo = DocumentRepository(db_session)

        document = repo.create(**sample_document_data)
        result = repo.delete(document.id)

        assert result is True
        assert repo.get_by_id(document.id) is None

    def test_delete_posted_document_fails(self, db_session, sample_document_data):
        """Удаление проведённого документа — ошибка"""
        repo = DocumentRepository(db_session)

        sample_document_data["status"] = DocumentStatus.POSTED
        document = repo.create(**sample_document_data)

        with pytest.raises(ValueError) as exc_info:
            repo.delete(document.id)

        assert "posted" in str(exc_info.value).lower()

    def test_delete_not_found(self, db_session):
        """Удаление несуществующего — ошибка"""
        repo = DocumentRepository(db_session)

        with pytest.raises(NotFoundError):
            repo.delete(uuid4())


class TestDocumentAutoNumbering:
    """Тесты автонумерации документов"""

    def test_get_next_number_first(self, db_session, sample_company_id):
        """Первый номер в году"""
        repo = DocumentRepository(db_session)

        number = repo.get_next_number(
            company_id=sample_company_id,
            document_type=DocumentType.INVOICE,
            prefix="INV",
            year=2024,
        )

        assert number == "INV-2024-0001"

    def test_get_next_number_increments(self, db_session, sample_company_id):
        """Инкремент номера"""
        repo = DocumentRepository(db_session)

        # Создаём документы
        for _ in range(3):
            number = repo.get_next_number(
                sample_company_id, DocumentType.INVOICE, "INV", 2024
            )
            repo.create(
                company_id=sample_company_id,
                document_type=DocumentType.INVOICE,
                document_number=number,
                document_date=date.today(),
                status=DocumentStatus.DRAFT,
            )

        next_number = repo.get_next_number(
            sample_company_id, DocumentType.INVOICE, "INV", 2024
        )

        assert next_number == "INV-2024-0004"

    def test_get_next_number_different_types(self, db_session, sample_company_id):
        """Разные типы — независимая нумерация"""
        repo = DocumentRepository(db_session)

        # Создаём INVOICE
        repo.create(
            company_id=sample_company_id,
            document_type=DocumentType.INVOICE,
            document_number="INV-2024-0001",
            document_date=date.today(),
            status=DocumentStatus.DRAFT,
        )

        # Следующий BILL — c 0001
        bill_number = repo.get_next_number(
            sample_company_id, DocumentType.BILL, "BILL", 2024
        )

        assert bill_number == "BILL-2024-0001"
