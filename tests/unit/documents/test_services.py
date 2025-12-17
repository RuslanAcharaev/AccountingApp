"""
Тесты сервисного слоя documents.
"""

from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from app.models.document import DocumentStatus, DocumentType
from app.schemas.document import DocumentCreate, DocumentUpdate
from app.services.document_service import DocumentService

from shared.utils.exceptions import NotFoundError, ValidationError


class TestDocumentServiceCreate:
    """Тесты создания документа"""

    def test_create_document_success(self, mock_db_session, mock_users_client):
        """Успешное создание документа"""
        service = DocumentService(mock_db_session, mock_users_client)

        company_id = uuid4()
        data = DocumentCreate(
            company_id=company_id,
            document_type=DocumentType.INVOICE,
            document_number="INV-2024-0001",
            document_date=date.today(),
            amount=Decimal("10000.00"),
        )

        mock_document = MagicMock()
        mock_document.id = uuid4()
        mock_document.company_id = company_id
        mock_document.document_type = DocumentType.INVOICE
        mock_document.document_number = "INV-2024-0001"
        mock_document.document_date = date.today()
        mock_document.counterparty_id = None
        mock_document.counterparty_name = None
        mock_document.amount = Decimal("10000.00")
        mock_document.currency = "RUB"
        mock_document.vat_amount = None
        mock_document.description = None
        mock_document.notes = None
        mock_document.status = DocumentStatus.DRAFT
        mock_document.is_incoming = True
        mock_document.journal_entry_id = None
        mock_document.created_at = "2024-01-01T00:00:00"
        mock_document.updated_at = "2024-01-01T00:00:00"
        mock_document.created_by = None

        with patch.object(service.repository, "get_by_number", return_value=None):
            with patch.object(service.repository, "create", return_value=mock_document):
                result = service.create_document(data)

        assert result.document_number == "INV-2024-0001"
        assert result.amount == Decimal("10000.00")
        mock_users_client.validate_company.assert_called_once_with(company_id)

    def test_create_document_duplicate_number_fails(
        self, mock_db_session, mock_users_client
    ):
        """Дублирующийся номер — ошибка"""
        service = DocumentService(mock_db_session, mock_users_client)

        data = DocumentCreate(
            company_id=uuid4(),
            document_type=DocumentType.INVOICE,
            document_number="INV-EXISTING",
            document_date=date.today(),
        )

        existing = MagicMock()
        existing.document_number = "INV-EXISTING"

        with patch.object(service.repository, "get_by_number", return_value=existing):
            with pytest.raises(ValidationError) as exc_info:
                service.create_document(data)

        assert "already exists" in str(exc_info.value).lower()

    def test_create_document_invalid_company_fails(
        self, mock_db_session, mock_users_client
    ):
        """Несуществующая компания — ошибка"""
        mock_users_client.validate_company.side_effect = NotFoundError("Company", "xxx")

        service = DocumentService(mock_db_session, mock_users_client)

        data = DocumentCreate(
            company_id=uuid4(),
            document_type=DocumentType.INVOICE,
            document_number="INV-001",
            document_date=date.today(),
        )

        with pytest.raises(NotFoundError):
            service.create_document(data)


class TestDocumentServiceUpdate:
    """Тесты обновления документа"""

    def test_update_document_success(self, mock_db_session, mock_users_client):
        """Успешное обновление"""
        service = DocumentService(mock_db_session, mock_users_client)

        document_id = uuid4()

        mock_document = MagicMock()
        mock_document.id = document_id
        mock_document.company_id = uuid4()
        mock_document.document_type = DocumentType.INVOICE
        mock_document.document_number = "INV-001"
        mock_document.status = DocumentStatus.DRAFT
        mock_document.is_editable = True

        updated_document = MagicMock()
        updated_document.id = document_id
        updated_document.company_id = mock_document.company_id
        updated_document.document_type = DocumentType.INVOICE
        updated_document.document_number = "INV-001"
        updated_document.document_date = date.today()
        updated_document.counterparty_id = None
        updated_document.counterparty_name = None
        updated_document.amount = Decimal("15000.00")
        updated_document.currency = "RUB"
        updated_document.vat_amount = None
        updated_document.description = None
        updated_document.notes = None
        updated_document.status = DocumentStatus.DRAFT
        updated_document.is_incoming = True
        updated_document.journal_entry_id = None
        updated_document.created_at = "2024-01-01T00:00:00"
        updated_document.updated_at = "2024-01-02T00:00:00"
        updated_document.created_by = None

        data = DocumentUpdate(amount=Decimal("15000.00"))

        with patch.object(service.repository, "get_by_id", return_value=mock_document):
            with patch.object(
                service.repository, "update", return_value=updated_document
            ):
                result = service.update_document(document_id, data)

        assert result.amount == Decimal("15000.00")

    def test_update_posted_document_fails(self, mock_db_session, mock_users_client):
        """Обновление проведённого документа — ошибка"""
        service = DocumentService(mock_db_session, mock_users_client)

        mock_document = MagicMock()
        mock_document.id = uuid4()
        mock_document.status = DocumentStatus.POSTED
        mock_document.is_editable = False  # Posted = not editable

        data = DocumentUpdate(amount=Decimal("15000.00"))

        with patch.object(service.repository, "get_by_id", return_value=mock_document):
            with pytest.raises(ValidationError) as exc_info:
                service.update_document(mock_document.id, data)

        assert "cannot be edited" in str(exc_info.value).lower()

    def test_update_number_checks_uniqueness(self, mock_db_session, mock_users_client):
        """При изменении номера проверяется уникальность"""
        service = DocumentService(mock_db_session, mock_users_client)

        document_id = uuid4()

        mock_document = MagicMock()
        mock_document.id = document_id
        mock_document.company_id = uuid4()
        mock_document.document_type = DocumentType.INVOICE
        mock_document.document_number = "INV-001"
        mock_document.status = DocumentStatus.DRAFT
        mock_document.is_editable = True

        existing = MagicMock()
        existing.id = uuid4()  # Другой документ
        existing.document_number = "INV-002"

        data = DocumentUpdate(document_number="INV-002")

        with patch.object(service.repository, "get_by_id", return_value=mock_document):
            with patch.object(
                service.repository, "get_by_number", return_value=existing
            ):
                with pytest.raises(ValidationError) as exc_info:
                    service.update_document(document_id, data)

        assert "already exists" in str(exc_info.value).lower()


class TestDocumentStatusTransitions:
    """Тесты переходов статусов"""

    @pytest.mark.parametrize(
        "from_status,to_status,allowed",
        [
            # Из DRAFT
            (DocumentStatus.DRAFT, DocumentStatus.PENDING, True),
            (DocumentStatus.DRAFT, DocumentStatus.APPROVED, True),
            (DocumentStatus.DRAFT, DocumentStatus.CANCELLED, True),
            (DocumentStatus.DRAFT, DocumentStatus.POSTED, False),
            # Из PENDING
            (DocumentStatus.PENDING, DocumentStatus.APPROVED, True),
            (DocumentStatus.PENDING, DocumentStatus.DRAFT, True),
            (DocumentStatus.PENDING, DocumentStatus.CANCELLED, True),
            (DocumentStatus.PENDING, DocumentStatus.POSTED, False),
            # Из APPROVED
            (DocumentStatus.APPROVED, DocumentStatus.POSTED, True),
            (DocumentStatus.APPROVED, DocumentStatus.CANCELLED, True),
            (DocumentStatus.APPROVED, DocumentStatus.DRAFT, False),
            # Из POSTED
            (DocumentStatus.POSTED, DocumentStatus.CANCELLED, True),
            (DocumentStatus.POSTED, DocumentStatus.ARCHIVED, True),
            (DocumentStatus.POSTED, DocumentStatus.DRAFT, False),
            # Из CANCELLED
            (DocumentStatus.CANCELLED, DocumentStatus.ARCHIVED, True),
            (DocumentStatus.CANCELLED, DocumentStatus.DRAFT, False),
            # Из ARCHIVED — никуда
            (DocumentStatus.ARCHIVED, DocumentStatus.DRAFT, False),
            (DocumentStatus.ARCHIVED, DocumentStatus.CANCELLED, False),
        ],
    )
    def test_status_transition(
        self,
        mock_db_session,
        mock_users_client,
        from_status,
        to_status,
        allowed,
    ):
        """Проверка допустимости переходов статусов"""
        service = DocumentService(mock_db_session, mock_users_client)

        document_id = uuid4()

        mock_document = MagicMock()
        mock_document.id = document_id
        mock_document.status = from_status

        with patch.object(service.repository, "get_by_id", return_value=mock_document):
            if allowed:
                updated = MagicMock()
                updated.id = document_id
                updated.company_id = uuid4()
                updated.document_type = DocumentType.INVOICE
                updated.document_number = "INV-001"
                updated.document_date = date.today()
                updated.counterparty_id = None
                updated.counterparty_name = None
                updated.amount = None
                updated.currency = "RUB"
                updated.vat_amount = None
                updated.description = None
                updated.notes = None
                updated.status = to_status
                updated.is_incoming = True
                updated.journal_entry_id = None
                updated.created_at = "2024-01-01"
                updated.updated_at = "2024-01-02"
                updated.created_by = None

                with patch.object(
                    service.repository, "update_status", return_value=updated
                ):
                    result = service.change_status(document_id, to_status)
                    assert result.status == to_status
            else:
                with pytest.raises(ValidationError) as exc_info:
                    service.change_status(document_id, to_status)

                assert "cannot change status" in str(exc_info.value).lower()


class TestDocumentServiceDelete:
    """Тесты удаления документа"""

    def test_delete_draft_success(self, mock_db_session, mock_users_client):
        """Удаление черновика"""
        service = DocumentService(mock_db_session, mock_users_client)

        document_id = uuid4()

        mock_document = MagicMock()
        mock_document.id = document_id
        mock_document.status = DocumentStatus.DRAFT
        mock_document.is_posted = False

        with patch.object(service.repository, "get_by_id", return_value=mock_document):
            with patch.object(service.repository, "delete", return_value=True):
                result = service.delete_document(document_id)

        assert result is True

    def test_delete_posted_fails(self, mock_db_session, mock_users_client):
        """Удаление проведённого — ошибка"""
        service = DocumentService(mock_db_session, mock_users_client)

        document_id = uuid4()

        mock_document = MagicMock()
        mock_document.id = document_id
        mock_document.status = DocumentStatus.POSTED
        mock_document.is_posted = True

        with patch.object(service.repository, "get_by_id", return_value=mock_document):
            with pytest.raises(ValidationError) as exc_info:
                service.delete_document(document_id)

        assert "cannot be deleted" in str(exc_info.value).lower()


class TestDocumentServiceAutoNumber:
    """Тесты автонумерации"""

    def test_get_next_document_number(self, mock_db_session, mock_users_client):
        """Получение следующего номера"""
        service = DocumentService(mock_db_session, mock_users_client)

        company_id = uuid4()

        with patch.object(
            service.repository, "get_next_number", return_value="INV-2024-0001"
        ):
            number = service.get_next_document_number(company_id, DocumentType.INVOICE)

        assert number == "INV-2024-0001"

    def test_create_with_auto_number(self, mock_db_session, mock_users_client):
        """Создание c автоматическим номером"""
        service = DocumentService(mock_db_session, mock_users_client)

        company_id = uuid4()

        data = DocumentCreate(
            company_id=company_id,
            document_type=DocumentType.INVOICE,
            document_number="auto",
            document_date=date.today(),
        )

        mock_document = MagicMock()
        mock_document.id = uuid4()
        mock_document.company_id = company_id
        mock_document.document_type = DocumentType.INVOICE
        mock_document.document_number = "INV-2024-0001"
        mock_document.document_date = date.today()
        mock_document.counterparty_id = None
        mock_document.counterparty_name = None
        mock_document.amount = None
        mock_document.currency = "RUB"
        mock_document.vat_amount = None
        mock_document.description = None
        mock_document.notes = None
        mock_document.status = DocumentStatus.DRAFT
        mock_document.is_incoming = True
        mock_document.journal_entry_id = None
        mock_document.created_at = "2024-01-01"
        mock_document.updated_at = "2024-01-01"
        mock_document.created_by = None

        with patch.object(
            service.repository, "get_next_number", return_value="INV-2024-0001"
        ):
            with patch.object(service.repository, "get_by_number", return_value=None):
                with patch.object(
                    service.repository, "create", return_value=mock_document
                ):
                    result = service.create_document_with_auto_number(data)

        assert result.document_number == "INV-2024-0001"
