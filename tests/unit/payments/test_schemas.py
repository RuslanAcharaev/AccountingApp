"""
Тесты Pydantic схем payments сервиса.
"""

from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest
from app.models.payment import PaymentMethod, PaymentStatus, PaymentType
from app.schemas.payment import PaymentCreate, PaymentUpdate
from pydantic import ValidationError


class TestPaymentCreateSchema:
    """Тесты схемы создания платежа"""

    def test_create_valid_minimal(self):
        """Минимальные обязательные поля"""
        data = PaymentCreate(
            company_id=uuid4(),
            payment_type=PaymentType.INCOMING,
            payment_number="PAY-001",
            payment_date=date.today(),
            amount=Decimal("10000.00"),
        )

        assert data.payment_type == PaymentType.INCOMING
        assert data.payment_number == "PAY-001"
        assert data.amount == Decimal("10000.00")
        assert data.currency == "RUB"  # default
        assert data.payment_method == PaymentMethod.BANK_TRANSFER  # default
        assert data.status == PaymentStatus.PENDING  # default

    def test_create_valid_full(self):
        """Bce поля заполнены"""
        company_id = uuid4()
        counterparty_id = uuid4()
        document_id = uuid4()

        data = PaymentCreate(
            company_id=company_id,
            payment_type=PaymentType.OUTGOING,
            payment_number="PAY-OUT-2024-0001",
            payment_date=date(2024, 1, 15),
            amount=Decimal("100000.00"),
            currency="USD",
            payment_method=PaymentMethod.BANK_TRANSFER,
            counterparty_id=counterparty_id,
            counterparty_name="OOO Поставщик",
            bank_account="40702810400000012345",
            bank_name="Сбербанк",
            description="Оплата по договору №123",
            document_id=document_id,
            status=PaymentStatus.PROCESSING,
        )

        assert data.company_id == company_id
        assert data.payment_type == PaymentType.OUTGOING
        assert data.counterparty_id == counterparty_id
        assert data.document_id == document_id
        assert data.currency == "USD"

    def test_create_empty_number_fails(self):
        """Пустой номер платежа — ошибка"""
        with pytest.raises(ValidationError) as exc_info:
            PaymentCreate(
                company_id=uuid4(),
                payment_type=PaymentType.INCOMING,
                payment_number="",
                payment_date=date.today(),
                amount=Decimal("1000.00"),
            )

        errors = exc_info.value.errors()
        assert any(e["loc"] == ("payment_number",) for e in errors)

    def test_create_negative_amount_fails(self):
        """Отрицательная сумма — ошибка"""
        with pytest.raises(ValidationError) as exc_info:
            PaymentCreate(
                company_id=uuid4(),
                payment_type=PaymentType.INCOMING,
                payment_number="PAY-001",
                payment_date=date.today(),
                amount=Decimal("-100.00"),
            )

        errors = exc_info.value.errors()
        assert any(e["loc"] == ("amount",) for e in errors)

    def test_create_zero_amount_fails(self):
        """Нулевая сумма — ошибка"""
        with pytest.raises(ValidationError) as exc_info:
            PaymentCreate(
                company_id=uuid4(),
                payment_type=PaymentType.INCOMING,
                payment_number="PAY-001",
                payment_date=date.today(),
                amount=Decimal("0.00"),
            )

        errors = exc_info.value.errors()
        assert any(e["loc"] == ("amount",) for e in errors)

    def test_create_currency_uppercase(self):
        """Валюта приводится к uppercase"""
        data = PaymentCreate(
            company_id=uuid4(),
            payment_type=PaymentType.INCOMING,
            payment_number="PAY-001",
            payment_date=date.today(),
            amount=Decimal("1000.00"),
            currency="eur",
        )

        assert data.currency == "EUR"

    def test_create_all_payment_types(self):
        """Проверка всех типов платежей"""
        for payment_type in PaymentType:
            data = PaymentCreate(
                company_id=uuid4(),
                payment_type=payment_type,
                payment_number=f"PAY-{payment_type.value}-001",
                payment_date=date.today(),
                amount=Decimal("1000.00"),
            )
            assert data.payment_type == payment_type

    def test_create_all_payment_methods(self):
        """Проверка всех способов оплаты"""
        for method in PaymentMethod:
            data = PaymentCreate(
                company_id=uuid4(),
                payment_type=PaymentType.INCOMING,
                payment_number="PAY-001",
                payment_date=date.today(),
                amount=Decimal("1000.00"),
                payment_method=method,
            )
            assert data.payment_method == method

    def test_create_all_statuses(self):
        """Проверка всех статусов"""
        for status in PaymentStatus:
            data = PaymentCreate(
                company_id=uuid4(),
                payment_type=PaymentType.INCOMING,
                payment_number="PAY-001",
                payment_date=date.today(),
                amount=Decimal("1000.00"),
                status=status,
            )
            assert data.status == status


class TestPaymentUpdateSchema:
    """Тесты схемы обновления платежа"""

    def test_update_partial(self):
        """Частичное обновление"""
        data = PaymentUpdate(amount=Decimal("20000.00"))

        dump = data.model_dump(exclude_unset=True)
        assert dump == {"amount": Decimal("20000.00")}

    def test_update_multiple_fields(self):
        """Обновление нескольких полей"""
        data = PaymentUpdate(
            payment_number="PAY-UPDATED",
            amount=Decimal("30000.00"),
            status=PaymentStatus.PROCESSING,
        )

        dump = data.model_dump(exclude_unset=True)
        assert len(dump) == 3

    def test_update_currency_uppercase(self):
        """Валюта приводится к uppercase при обновлении"""
        data = PaymentUpdate(currency="usd")

        assert data.currency == "USD"

    def test_update_empty_valid(self):
        """Пустое обновление валидно"""
        data = PaymentUpdate()

        dump = data.model_dump(exclude_unset=True)
        assert dump == {}

    def test_update_invalid_amount_fails(self):
        """Невалидная сумма при обновлении — ошибка"""
        with pytest.raises(ValidationError):
            PaymentUpdate(amount=Decimal("-100.00"))
