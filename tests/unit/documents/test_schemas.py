"""
Тесты Pydantic схем documents сервиса.
"""

from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest
from app.models.document import DocumentStatus, DocumentType
from app.schemas.document import (
    DocumentCreate,
    DocumentFilter,
    DocumentUpdate,
)
from pydantic import ValidationError


class TestDocumentCreateSchema:
    """Тесты схемы создания документа"""

    def test_create_valid_minimal(self):
        """Минимальные обязательные поля"""
        data = DocumentCreate(
            company_id=uuid4(),
            document_type=DocumentType.INVOICE,
            document_number="INV-001",
            document_date=date.today(),
        )

        assert data.document_type == DocumentType.INVOICE
        assert data.document_number == "INV-001"
        assert data.currency == "RUB"  # default
        assert data.status == DocumentStatus.DRAFT  # default
        assert data.is_incoming is True  # default

    def test_create_valid_full(self):
        """Bce поля заполнены"""
        company_id = uuid4()
        counterparty_id = uuid4()
        user_id = uuid4()

        data = DocumentCreate(
            company_id=company_id,
            document_type=DocumentType.BILL,
            document_number="BILL-2024-0001",
            document_date=date(2024, 1, 15),
            counterparty_id=counterparty_id,
            counterparty_name="OOO Поставщик",
            amount=Decimal("50000.00"),
            currency="USD",
            vat_amount=Decimal("10000.00"),
            description="Счёт-фактура за услуги",
            notes="Оплатить до 01.02.2024",
            status=DocumentStatus.PENDING,
            is_incoming=False,
            created_by=user_id,
        )

        assert data.company_id == company_id
        assert data.counterparty_id == counterparty_id
        assert data.amount == Decimal("50000.00")
        assert data.currency == "USD"
        assert data.is_incoming is False

    def test_create_empty_number_fails(self):
        """Пустой номер документа — ошибка"""
        with pytest.raises(ValidationError) as exc_info:
            DocumentCreate(
                company_id=uuid4(),
                document_type=DocumentType.INVOICE,
                document_number="",
                document_date=date.today(),
            )

        errors = exc_info.value.errors()
        assert any(e["loc"] == ("document_number",) for e in errors)

    def test_create_number_too_long_fails(self):
        """Слишком длинный номер — ошибка"""
        with pytest.raises(ValidationError) as exc_info:
            DocumentCreate(
                company_id=uuid4(),
                document_type=DocumentType.INVOICE,
                document_number="X" * 60,  # > 50
                document_date=date.today(),
            )

        errors = exc_info.value.errors()
        assert any(e["loc"] == ("document_number",) for e in errors)

    def test_create_negative_amount_fails(self):
        """Отрицательная сумма — ошибка"""
        with pytest.raises(ValidationError) as exc_info:
            DocumentCreate(
                company_id=uuid4(),
                document_type=DocumentType.INVOICE,
                document_number="INV-001",
                document_date=date.today(),
                amount=Decimal("-100.00"),
            )

        errors = exc_info.value.errors()
        assert any(e["loc"] == ("amount",) for e in errors)

    def test_create_currency_uppercase(self):
        """Валюта приводится к uppercase"""
        data = DocumentCreate(
            company_id=uuid4(),
            document_type=DocumentType.INVOICE,
            document_number="INV-001",
            document_date=date.today(),
            currency="usd",
        )

        assert data.currency == "USD"

    def test_create_invalid_currency_length_fails(self):
        """Неверная длина валюты — ошибка"""
        with pytest.raises(ValidationError) as exc_info:
            DocumentCreate(
                company_id=uuid4(),
                document_type=DocumentType.INVOICE,
                document_number="INV-001",
                document_date=date.today(),
                currency="EURO",  # 4 символа
            )

        errors = exc_info.value.errors()
        assert any(e["loc"] == ("currency",) for e in errors)

    def test_create_all_document_types(self):
        """Проверка всех типов документов"""
        for doc_type in DocumentType:
            data = DocumentCreate(
                company_id=uuid4(),
                document_type=doc_type,
                document_number=f"{doc_type.value}-001",
                document_date=date.today(),
            )
            assert data.document_type == doc_type

    def test_create_all_statuses(self):
        """Проверка всех статусов"""
        for status in DocumentStatus:
            data = DocumentCreate(
                company_id=uuid4(),
                document_type=DocumentType.INVOICE,
                document_number="INV-001",
                document_date=date.today(),
                status=status,
            )
            assert data.status == status


class TestDocumentUpdateSchema:
    """Тесты схемы обновления документа"""

    def test_update_partial(self):
        """Частичное обновление"""
        data = DocumentUpdate(document_number="INV-002")

        dump = data.model_dump(exclude_unset=True)
        assert dump == {"document_number": "INV-002"}

    def test_update_multiple_fields(self):
        """Обновление нескольких полей"""
        data = DocumentUpdate(
            document_number="INV-002",
            amount=Decimal("15000.00"),
            status=DocumentStatus.APPROVED,
        )

        dump = data.model_dump(exclude_unset=True)
        assert len(dump) == 3
        assert dump["amount"] == Decimal("15000.00")
        assert dump["status"] == DocumentStatus.APPROVED

    def test_update_currency_uppercase(self):
        """Валюта приводится к uppercase при обновлении"""
        data = DocumentUpdate(currency="eur")

        assert data.currency == "EUR"

    def test_update_empty_valid(self):
        """Пустое обновление валидно"""
        data = DocumentUpdate()

        dump = data.model_dump(exclude_unset=True)
        assert dump == {}


class TestDocumentFilterSchema:
    """Тесты схемы фильтрации"""

    def test_filter_empty(self):
        """Пустой фильтр"""
        data = DocumentFilter()

        dump = data.model_dump(exclude_none=True)
        assert dump == {}

    def test_filter_by_type_and_status(self):
        """Фильтр по типу и статусу"""
        data = DocumentFilter(
            document_type=DocumentType.INVOICE,
            status=DocumentStatus.APPROVED,
        )

        assert data.document_type == DocumentType.INVOICE
        assert data.status == DocumentStatus.APPROVED

    def test_filter_by_date_range(self):
        """Фильтр по диапазону дат"""
        data = DocumentFilter(
            date_from=date(2024, 1, 1),
            date_to=date(2024, 12, 31),
        )

        assert data.date_from == date(2024, 1, 1)
        assert data.date_to == date(2024, 12, 31)

    def test_filter_by_amount_range(self):
        """Фильтр по диапазону сумм"""
        data = DocumentFilter(
            min_amount=Decimal("1000.00"),
            max_amount=Decimal("50000.00"),
        )

        assert data.min_amount == Decimal("1000.00")
        assert data.max_amount == Decimal("50000.00")

    def test_filter_by_counterparty(self):
        """Фильтр по контрагенту"""
        counterparty_id = uuid4()
        data = DocumentFilter(counterparty_id=counterparty_id)

        assert data.counterparty_id == counterparty_id

    def test_filter_incoming_outgoing(self):
        """Фильтр по направлению документа"""
        incoming = DocumentFilter(is_incoming=True)
        outgoing = DocumentFilter(is_incoming=False)

        assert incoming.is_incoming is True
        assert outgoing.is_incoming is False
