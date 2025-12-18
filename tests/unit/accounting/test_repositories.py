"""
Тесты репозиториев accounting сервиса.
"""

from datetime import date, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from app.repositories.account_repository import AccountRepository
from app.repositories.transaction_repository import TransactionRepository

from shared.models.accounting import AccountType
from shared.utils.exceptions import NotFoundError


class TestAccountRepository:
    """Тесты репозитория счетов"""

    def test_create_account(self, db_session, sample_account_data):
        """Создание счёта"""
        repo = AccountRepository(db_session)

        account = repo.create(**sample_account_data)

        assert account.id is not None
        assert account.number == sample_account_data["number"]
        assert account.name == sample_account_data["name"]
        assert account.type == sample_account_data["type"]
        assert account.balance == Decimal("0.00")
        assert account.is_active is True

    def test_get_account_by_id(self, db_session, sample_account_data):
        """Получение счёта по ID"""
        repo = AccountRepository(db_session)

        created = repo.create(**sample_account_data)
        found = repo.get_by_id(created.id)

        assert found is not None
        assert found.id == created.id
        assert found.number == created.number

    def test_get_account_by_id_not_found(self, db_session):
        """Несуществующий счёт — None"""
        repo = AccountRepository(db_session)

        result = repo.get_by_id(uuid4())

        assert result is None

    def test_get_account_by_number(self, db_session, sample_account_data):
        """Получение счёта по номеру и компании"""
        repo = AccountRepository(db_session)

        created = repo.create(**sample_account_data)
        found = repo.get_by_number(
            sample_account_data["company_id"],
            sample_account_data["number"],
        )

        assert found is not None
        assert found.id == created.id

    def test_get_accounts_by_company(self, db_session, sample_company_id):
        """Получение всех счетов компании"""
        repo = AccountRepository(db_session)

        # Создаём несколько счетов
        for _, (number, name, acc_type) in enumerate(
            [
                ("51", "Расчётные счета", AccountType.ASSET),
                ("60", "Расчёты c поставщиками", AccountType.LIABILITY),
                ("90", "Продажи", AccountType.REVENUE),
            ]
        ):
            repo.create(
                company_id=sample_company_id,
                number=number,
                name=name,
                type=acc_type,
            )

        accounts = repo.get_by_company(sample_company_id)

        assert len(accounts) == 3

    def test_get_accounts_by_type(self, db_session, sample_company_id):
        """Получение счетов по типу"""
        repo = AccountRepository(db_session)

        # Создаём счета разных типов
        repo.create(
            company_id=sample_company_id,
            number="51",
            name="Расчётные счета",
            type=AccountType.ASSET,
        )
        repo.create(
            company_id=sample_company_id,
            number="50",
            name="Kacca",
            type=AccountType.ASSET,
        )
        repo.create(
            company_id=sample_company_id,
            number="60",
            name="Поставщики",
            type=AccountType.LIABILITY,
        )

        asset_accounts = repo.get_by_type(sample_company_id, AccountType.ASSET)

        assert len(asset_accounts) == 2
        assert all(a.type == AccountType.ASSET for a in asset_accounts)

    def test_update_balance(self, db_session, sample_account_data):
        """Обновление баланса счёта"""
        repo = AccountRepository(db_session)

        account = repo.create(**sample_account_data)
        assert account.balance == Decimal("0.00")

        # Добавляем к балансу
        updated = repo.update_balance(account.id, Decimal("5000.00"))
        assert updated.balance == Decimal("5000.00")

        # Добавляем ещё
        updated = repo.update_balance(account.id, Decimal("3000.00"))
        assert updated.balance == Decimal("8000.00")

        # Уменьшаем
        updated = repo.update_balance(account.id, Decimal("-2000.00"))
        assert updated.balance == Decimal("6000.00")

    def test_update_account(self, db_session, sample_account_data):
        """Обновление данных счёта"""
        repo = AccountRepository(db_session)

        account = repo.create(**sample_account_data)
        updated = repo.update(account.id, name="Новое название", is_active=False)

        assert updated.name == "Новое название"
        assert updated.is_active is False
        assert updated.number == sample_account_data["number"]  # He изменился

    def test_delete_account(self, db_session, sample_account_data):
        """Удаление счёта"""
        repo = AccountRepository(db_session)

        account = repo.create(**sample_account_data)
        result = repo.delete(account.id)

        assert result is True
        assert repo.get_by_id(account.id) is None

    def test_delete_account_not_found(self, db_session):
        """Удаление несуществующего счёта — ошибка"""
        repo = AccountRepository(db_session)

        with pytest.raises(NotFoundError):
            repo.delete(uuid4())


class TestTransactionRepository:
    """Тесты репозитория проводок"""

    def test_create_transaction(self, db_session, created_accounts, sample_company_id):
        """Создание проводки"""
        repo = TransactionRepository(db_session)

        transaction = repo.create(
            company_id=sample_company_id,
            transaction_date=date.today(),
            debit_account_id=created_accounts["asset"].id,
            credit_account_id=created_accounts["revenue"].id,
            amount=Decimal("10000.00"),
            description="Поступление выручки",
        )

        assert transaction.id is not None
        assert transaction.amount == Decimal("10000.00")
        assert transaction.description == "Поступление выручки"

    def test_get_transaction_by_id(
        self, db_session, created_accounts, sample_company_id
    ):
        """Получение проводки по ID"""
        repo = TransactionRepository(db_session)

        created = repo.create(
            company_id=sample_company_id,
            transaction_date=date.today(),
            debit_account_id=created_accounts["asset"].id,
            credit_account_id=created_accounts["revenue"].id,
            amount=Decimal("5000.00"),
            description="Тест",
        )

        found = repo.get_by_id(created.id)

        assert found is not None
        assert found.id == created.id

    def test_get_transactions_by_company(
        self, db_session, created_accounts, sample_company_id
    ):
        """Получение проводок компании"""
        repo = TransactionRepository(db_session)

        # Создаём несколько проводок
        for i in range(3):
            repo.create(
                company_id=sample_company_id,
                transaction_date=date.today(),
                debit_account_id=created_accounts["asset"].id,
                credit_account_id=created_accounts["revenue"].id,
                amount=Decimal(f"{(i + 1) * 1000}.00"),
                description=f"Проводка {i + 1}",
            )

        transactions = repo.get_by_company(sample_company_id)

        assert len(transactions) == 3

    def test_get_transactions_by_date_range(
        self, db_session, created_accounts, sample_company_id
    ):
        """Фильтрация проводок по датам"""
        repo = TransactionRepository(db_session)

        today = date.today()
        yesterday = today - timedelta(days=1)
        last_week = today - timedelta(days=7)

        # Проводка за вчера
        repo.create(
            company_id=sample_company_id,
            transaction_date=yesterday,
            debit_account_id=created_accounts["asset"].id,
            credit_account_id=created_accounts["revenue"].id,
            amount=Decimal("1000.00"),
            description="Вчера",
        )

        # Проводка за неделю назад
        repo.create(
            company_id=sample_company_id,
            transaction_date=last_week,
            debit_account_id=created_accounts["asset"].id,
            credit_account_id=created_accounts["revenue"].id,
            amount=Decimal("2000.00"),
            description="Неделю назад",
        )

        # Фильтруем: только за последние 3 дня
        three_days_ago = today - timedelta(days=3)
        transactions = repo.get_by_company(
            sample_company_id,
            start_date=three_days_ago,
        )

        assert len(transactions) == 1
        assert transactions[0].description == "Вчера"

    def test_get_transactions_by_account(
        self, db_session, created_accounts, sample_company_id
    ):
        """Получение проводок по счёту"""
        repo = TransactionRepository(db_session)

        asset_account = created_accounts["asset"]
        liability_account = created_accounts["liability"]

        # Проводка где asset в дебете
        repo.create(
            company_id=sample_company_id,
            transaction_date=date.today(),
            debit_account_id=asset_account.id,
            credit_account_id=created_accounts["revenue"].id,
            amount=Decimal("1000.00"),
            description="Дебет asset",
        )

        # Проводка где asset в кредите
        repo.create(
            company_id=sample_company_id,
            transaction_date=date.today(),
            debit_account_id=created_accounts["expense"].id,
            credit_account_id=asset_account.id,
            amount=Decimal("500.00"),
            description="Кредит asset",
        )

        # Проводка без участия asset
        repo.create(
            company_id=sample_company_id,
            transaction_date=date.today(),
            debit_account_id=created_accounts["expense"].id,
            credit_account_id=liability_account.id,
            amount=Decimal("300.00"),
            description="Без asset",
        )

        # Должны найти 2 проводки
        transactions = repo.get_by_account(asset_account.id)

        assert len(transactions) == 2

    def test_find_by_description(self, db_session, created_accounts, sample_company_id):
        """Поиск проводки по описанию"""
        repo = TransactionRepository(db_session)

        repo.create(
            company_id=sample_company_id,
            transaction_date=date.today(),
            debit_account_id=created_accounts["asset"].id,
            credit_account_id=created_accounts["revenue"].id,
            amount=Decimal("1000.00"),
            description="Оплата по счёту №123 от OOO Ромашка",
        )

        found = repo.find_by_description_contains(sample_company_id, "OOO Ромашка")

        assert found is not None
        assert "Ромашка" in found.description

    def test_delete_transaction(self, db_session, created_accounts, sample_company_id):
        """Удаление проводки"""
        repo = TransactionRepository(db_session)

        transaction = repo.create(
            company_id=sample_company_id,
            transaction_date=date.today(),
            debit_account_id=created_accounts["asset"].id,
            credit_account_id=created_accounts["revenue"].id,
            amount=Decimal("1000.00"),
            description="Тест",
        )

        result = repo.delete(transaction.id)

        assert result is True
        assert repo.get_by_id(transaction.id) is None
