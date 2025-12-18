"""
Тесты Pydantic схем accounting сервиса.
"""

from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest
from app.schemas.accounting import (
    AccountCreate,
    AccountUpdate,
    TransactionCreate,
)
from pydantic import ValidationError

from shared.models.accounting import AccountType


class TestAccountSchemas:
    """Тесты схем счёта"""

    def test_account_create_valid(self):
        """Валидные данные для создания счёта"""
        company_id = uuid4()
        data = AccountCreate(
            company_id=company_id,
            number="51",
            name="Расчётные счета",
            type=AccountType.ASSET,
        )

        assert data.company_id == company_id
        assert data.number == "51"
        assert data.name == "Расчётные счета"
        assert data.type == AccountType.ASSET
        assert data.parent_account_id is None

    def test_account_create_with_parent(self):
        """Создание субсчёта c родительским счётом"""
        parent_id = uuid4()
        data = AccountCreate(
            company_id=uuid4(),
            number="51.1",
            name="Расчётный счёт в Сбербанке",
            type=AccountType.ASSET,
            parent_account_id=parent_id,
        )

        assert data.parent_account_id == parent_id

    def test_account_create_empty_number_fails(self):
        """Пустой номер счёта — ошибка"""
        with pytest.raises(ValidationError) as exc_info:
            AccountCreate(
                company_id=uuid4(),
                number="",
                name="Тест",
                type=AccountType.ASSET,
            )

        errors = exc_info.value.errors()
        assert any(e["loc"] == ("number",) for e in errors)

    def test_account_create_number_too_long_fails(self):
        """Слишком длинный номер — ошибка"""
        with pytest.raises(ValidationError) as exc_info:
            AccountCreate(
                company_id=uuid4(),
                number="1" * 25,  # > 20 символов
                name="Тест",
                type=AccountType.ASSET,
            )

        errors = exc_info.value.errors()
        assert any(e["loc"] == ("number",) for e in errors)

    def test_account_create_all_types(self):
        """Проверка всех типов счетов"""
        for account_type in AccountType:
            data = AccountCreate(
                company_id=uuid4(),
                number="01",
                name=f"Счёт типа {account_type.value}",
                type=account_type,
            )
            assert data.type == account_type

    def test_account_update_partial(self):
        """Частичное обновление счёта"""
        data = AccountUpdate(name="Новое название")

        dump = data.model_dump(exclude_unset=True)
        assert dump == {"name": "Новое название"}

    def test_account_update_deactivate(self):
        """Деактивация счёта"""
        data = AccountUpdate(is_active=False)

        assert data.is_active is False


class TestTransactionSchemas:
    """Тесты схем проводки"""

    def test_transaction_create_valid(self):
        """Валидные данные для создания проводки"""
        company_id = uuid4()
        debit_id = uuid4()
        credit_id = uuid4()

        data = TransactionCreate(
            company_id=company_id,
            transaction_date=date(2024, 1, 15),
            debit_account_id=debit_id,
            credit_account_id=credit_id,
            amount=Decimal("10000.00"),
            description="Оплата поставщику",
        )

        assert data.company_id == company_id
        assert data.transaction_date == date(2024, 1, 15)
        assert data.debit_account_id == debit_id
        assert data.credit_account_id == credit_id
        assert data.amount == Decimal("10000.00")
        assert data.description == "Оплата поставщику"
        assert data.document_id is None

    def test_transaction_create_with_document(self):
        """Проводка co связанным документом"""
        document_id = uuid4()

        data = TransactionCreate(
            company_id=uuid4(),
            transaction_date=date.today(),
            debit_account_id=uuid4(),
            credit_account_id=uuid4(),
            amount=Decimal("5000.00"),
            description="Тест",
            document_id=document_id,
        )

        assert data.document_id == document_id

    def test_transaction_create_zero_amount_fails(self):
        """Нулевая сумма — ошибка"""
        with pytest.raises(ValidationError) as exc_info:
            TransactionCreate(
                company_id=uuid4(),
                transaction_date=date.today(),
                debit_account_id=uuid4(),
                credit_account_id=uuid4(),
                amount=Decimal("0.00"),
                description="Тест",
            )

        errors = exc_info.value.errors()
        assert any(e["loc"] == ("amount",) for e in errors)

    def test_transaction_create_negative_amount_fails(self):
        """Отрицательная сумма — ошибка"""
        with pytest.raises(ValidationError) as exc_info:
            TransactionCreate(
                company_id=uuid4(),
                transaction_date=date.today(),
                debit_account_id=uuid4(),
                credit_account_id=uuid4(),
                amount=Decimal("-100.00"),
                description="Тест",
            )

        errors = exc_info.value.errors()
        assert any(e["loc"] == ("amount",) for e in errors)

    def test_transaction_create_empty_description_fails(self):
        """Пустое описание — ошибка"""
        with pytest.raises(ValidationError) as exc_info:
            TransactionCreate(
                company_id=uuid4(),
                transaction_date=date.today(),
                debit_account_id=uuid4(),
                credit_account_id=uuid4(),
                amount=Decimal("100.00"),
                description="",
            )

        errors = exc_info.value.errors()
        assert any(e["loc"] == ("description",) for e in errors)

    def test_transaction_amount_precision(self):
        """Точность суммы — 2 знака после запятой"""
        data = TransactionCreate(
            company_id=uuid4(),
            transaction_date=date.today(),
            debit_account_id=uuid4(),
            credit_account_id=uuid4(),
            amount=Decimal("1234.56"),
            description="Тест",
        )

        assert data.amount == Decimal("1234.56")
