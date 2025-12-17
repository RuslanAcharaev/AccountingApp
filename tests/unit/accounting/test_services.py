"""
Тесты сервисного слоя accounting.
"""

from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from app.schemas.accounting import AccountCreate, TransactionCreate
from app.services.account_service import AccountService
from app.services.transaction_service import TransactionService

from shared.models.accounting import AccountType
from shared.utils.exceptions import NotFoundError, ValidationError


class TestAccountServiceCreate:
    """Тесты создания счёта"""

    def test_create_account_success(self, mock_db_session, mock_users_client):
        """Успешное создание счёта"""
        service = AccountService(mock_db_session, mock_users_client)

        company_id = uuid4()
        account_data = AccountCreate(
            company_id=company_id,
            number="51",
            name="Расчётные счета",
            type=AccountType.ASSET,
        )

        mock_account = MagicMock()
        mock_account.id = uuid4()
        mock_account.company_id = company_id
        mock_account.number = "51"
        mock_account.name = "Расчётные счета"
        mock_account.type = AccountType.ASSET
        mock_account.parent_account_id = None
        mock_account.balance = Decimal("0.00")
        mock_account.is_active = True
        mock_account.created_at = "2024-01-01T00:00:00"

        with patch.object(service.repository, "get_by_number", return_value=None):
            with patch.object(service.repository, "create", return_value=mock_account):
                result = service.create_account(account_data)

        assert result["number"] == "51"
        assert result["name"] == "Расчётные счета"
        assert result["type"] == AccountType.ASSET
        mock_users_client.validate_company.assert_called_once_with(company_id)

    def test_create_account_duplicate_number_fails(
        self, mock_db_session, mock_users_client
    ):
        """Дублирующийся номер счёта — ошибка"""
        service = AccountService(mock_db_session, mock_users_client)

        company_id = uuid4()
        account_data = AccountCreate(
            company_id=company_id,
            number="51",
            name="Расчётные счета",
            type=AccountType.ASSET,
        )

        existing_account = MagicMock()
        existing_account.number = "51"

        with patch.object(
            service.repository, "get_by_number", return_value=existing_account
        ):
            with pytest.raises(ValidationError) as exc_info:
                service.create_account(account_data)

        assert "number" in str(exc_info.value).lower() or "51" in str(exc_info.value)

    def test_create_account_invalid_company_fails(
        self, mock_db_session, mock_users_client
    ):
        """Несуществующая компания — ошибка"""
        mock_users_client.validate_company.side_effect = NotFoundError("Company", "xxx")

        service = AccountService(mock_db_session, mock_users_client)

        account_data = AccountCreate(
            company_id=uuid4(),
            number="51",
            name="Тест",
            type=AccountType.ASSET,
        )

        with pytest.raises(NotFoundError):
            service.create_account(account_data)

    def test_create_subaccount_with_valid_parent(
        self, mock_db_session, mock_users_client
    ):
        """Создание субсчёта c валидным родителем"""
        service = AccountService(mock_db_session, mock_users_client)

        company_id = uuid4()
        parent_id = uuid4()

        account_data = AccountCreate(
            company_id=company_id,
            number="51.1",
            name="Расчётный счёт в Сбербанке",
            type=AccountType.ASSET,
            parent_account_id=parent_id,
        )

        parent_account = MagicMock()
        parent_account.id = parent_id
        parent_account.company_id = company_id

        mock_account = MagicMock()
        mock_account.id = uuid4()
        mock_account.company_id = company_id
        mock_account.number = "51.1"
        mock_account.name = "Расчётный счёт в Сбербанке"
        mock_account.type = AccountType.ASSET
        mock_account.parent_account_id = parent_id
        mock_account.balance = Decimal("0.00")
        mock_account.is_active = True
        mock_account.created_at = "2024-01-01"

        with patch.object(service.repository, "get_by_number", return_value=None):
            with patch.object(
                service.repository, "get_by_id", return_value=parent_account
            ):
                with patch.object(
                    service.repository, "create", return_value=mock_account
                ):
                    result = service.create_account(account_data)

        assert result["parent_account_id"] == parent_id

    def test_create_subaccount_parent_different_company_fails(
        self, mock_db_session, mock_users_client
    ):
        """Родительский счёт из другой компании — ошибка"""
        service = AccountService(mock_db_session, mock_users_client)

        company_id = uuid4()
        other_company_id = uuid4()
        parent_id = uuid4()

        account_data = AccountCreate(
            company_id=company_id,
            number="51.1",
            name="Тест",
            type=AccountType.ASSET,
            parent_account_id=parent_id,
        )

        parent_account = MagicMock()
        parent_account.id = parent_id
        parent_account.company_id = other_company_id  # Другая компания!

        with patch.object(service.repository, "get_by_number", return_value=None):
            with patch.object(
                service.repository, "get_by_id", return_value=parent_account
            ):
                with pytest.raises(ValidationError) as exc_info:
                    service.create_account(account_data)

        assert "parent" in str(exc_info.value).lower()


class TestTransactionServiceCreate:
    """Тесты создания проводок"""

    def test_create_transaction_success(self, mock_db_session, mock_users_client):
        """Успешное создание проводки"""
        service = TransactionService(mock_db_session, mock_users_client)

        company_id = uuid4()
        debit_account_id = uuid4()
        credit_account_id = uuid4()

        transaction_data = TransactionCreate(
            company_id=company_id,
            transaction_date=date.today(),
            debit_account_id=debit_account_id,
            credit_account_id=credit_account_id,
            amount=Decimal("10000.00"),
            description="Поступление выручки",
        )

        # Mock счетов
        debit_account = MagicMock()
        debit_account.id = debit_account_id
        debit_account.company_id = company_id
        debit_account.is_active = True
        debit_account.type = AccountType.ASSET

        credit_account = MagicMock()
        credit_account.id = credit_account_id
        credit_account.company_id = company_id
        credit_account.is_active = True
        credit_account.type = AccountType.REVENUE

        mock_transaction = MagicMock()
        mock_transaction.id = uuid4()
        mock_transaction.company_id = company_id
        mock_transaction.transaction_date = date.today()
        mock_transaction.debit_account_id = debit_account_id
        mock_transaction.credit_account_id = credit_account_id
        mock_transaction.amount = Decimal("10000.00")
        mock_transaction.description = "Поступление выручки"
        mock_transaction.document_id = None
        mock_transaction.created_at = "2024-01-01"

        def get_by_id_side_effect(account_id):
            if account_id == debit_account_id:
                return debit_account
            elif account_id == credit_account_id:
                return credit_account
            return None

        with patch.object(
            service.account_repo, "get_by_id", side_effect=get_by_id_side_effect
        ):
            with patch.object(
                service.transaction_repo, "create", return_value=mock_transaction
            ):
                with patch.object(service.account_repo, "update_balance"):
                    result = service.create_transaction(transaction_data)

        assert result["amount"] == Decimal("10000.00")
        assert result["description"] == "Поступление выручки"

    def test_create_transaction_same_account_fails(
        self, mock_db_session, mock_users_client
    ):
        """Дебет и кредит один счёт — ошибка"""
        service = TransactionService(mock_db_session, mock_users_client)

        account_id = uuid4()

        transaction_data = TransactionCreate(
            company_id=uuid4(),
            transaction_date=date.today(),
            debit_account_id=account_id,
            credit_account_id=account_id,  # Тот же счёт!
            amount=Decimal("1000.00"),
            description="Тест",
        )

        mock_account = MagicMock()
        mock_account.id = account_id
        mock_account.company_id = transaction_data.company_id
        mock_account.is_active = True

        with patch.object(service.account_repo, "get_by_id", return_value=mock_account):
            with pytest.raises(ValidationError) as exc_info:
                service.create_transaction(transaction_data)

        assert "same" in str(exc_info.value).lower()

    def test_create_transaction_inactive_account_fails(
        self, mock_db_session, mock_users_client
    ):
        """Неактивный счёт — ошибка"""
        service = TransactionService(mock_db_session, mock_users_client)

        company_id = uuid4()
        debit_account_id = uuid4()
        credit_account_id = uuid4()

        transaction_data = TransactionCreate(
            company_id=company_id,
            transaction_date=date.today(),
            debit_account_id=debit_account_id,
            credit_account_id=credit_account_id,
            amount=Decimal("1000.00"),
            description="Тест",
        )

        debit_account = MagicMock()
        debit_account.id = debit_account_id
        debit_account.company_id = company_id
        debit_account.is_active = False  # Неактивен!

        credit_account = MagicMock()
        credit_account.id = credit_account_id
        credit_account.company_id = company_id
        credit_account.is_active = True

        def get_by_id_side_effect(account_id):
            if account_id == debit_account_id:
                return debit_account
            return credit_account

        with patch.object(
            service.account_repo, "get_by_id", side_effect=get_by_id_side_effect
        ):
            with pytest.raises(ValidationError) as exc_info:
                service.create_transaction(transaction_data)

        assert "active" in str(exc_info.value).lower()

    def test_create_transaction_account_different_company_fails(
        self, mock_db_session, mock_users_client
    ):
        """Счёт из другой компании — ошибка"""
        service = TransactionService(mock_db_session, mock_users_client)

        company_id = uuid4()
        other_company_id = uuid4()
        debit_account_id = uuid4()
        credit_account_id = uuid4()

        transaction_data = TransactionCreate(
            company_id=company_id,
            transaction_date=date.today(),
            debit_account_id=debit_account_id,
            credit_account_id=credit_account_id,
            amount=Decimal("1000.00"),
            description="Тест",
        )

        debit_account = MagicMock()
        debit_account.id = debit_account_id
        debit_account.company_id = other_company_id  # Другая компания!
        debit_account.is_active = True

        with patch.object(
            service.account_repo, "get_by_id", return_value=debit_account
        ):
            with pytest.raises(ValidationError) as exc_info:
                service.create_transaction(transaction_data)

        assert "company" in str(exc_info.value).lower()


class TestTransactionBalanceUpdates:
    """
    Тесты обновления балансов при создании проводок.

    Правила:
    - ASSET, EXPENSE: дебет +, кредит -
    - LIABILITY, EQUITY, REVENUE: кредит +, дебет -
    """

    def test_asset_to_revenue_updates_balances(
        self, db_session, created_accounts, sample_company_id, mock_users_client
    ):
        """
        Дт 51 (Asset) Кт 90 (Revenue) — поступление выручки.
        Asset дебет = +10000
        Revenue кредит = +10000
        """
        service = TransactionService(db_session, mock_users_client)

        transaction_data = TransactionCreate(
            company_id=sample_company_id,
            transaction_date=date.today(),
            debit_account_id=created_accounts["asset"].id,
            credit_account_id=created_accounts["revenue"].id,
            amount=Decimal("10000.00"),
            description="Поступление выручки",
        )

        service.create_transaction(transaction_data)

        # Проверяем балансы
        db_session.refresh(created_accounts["asset"])
        db_session.refresh(created_accounts["revenue"])

        assert created_accounts["asset"].balance == Decimal("10000.00")
        assert created_accounts["revenue"].balance == Decimal("10000.00")

    def test_expense_from_asset_updates_balances(
        self, db_session, created_accounts, sample_company_id, mock_users_client
    ):
        """
        Дт 26 (Expense) Кт 51 (Asset) — оплата расходов.
        Expense дебет = +5000
        Asset кредит = -5000
        """
        # Сначала пополняем счёт
        created_accounts["asset"].balance = Decimal("20000.00")
        db_session.commit()

        service = TransactionService(db_session, mock_users_client)

        transaction_data = TransactionCreate(
            company_id=sample_company_id,
            transaction_date=date.today(),
            debit_account_id=created_accounts["expense"].id,
            credit_account_id=created_accounts["asset"].id,
            amount=Decimal("5000.00"),
            description="Оплата расходов",
        )

        service.create_transaction(transaction_data)

        db_session.refresh(created_accounts["asset"])
        db_session.refresh(created_accounts["expense"])

        assert created_accounts["asset"].balance == Decimal("15000.00")  # 20000 - 5000
        assert created_accounts["expense"].balance == Decimal("5000.00")

    def test_liability_from_asset_updates_balances(
        self, db_session, created_accounts, sample_company_id, mock_users_client
    ):
        """
        Дт 60 (Liability) Кт 51 (Asset) — оплата поставщику.
        Liability дебет = -3000 (уменьшение долга)
        Asset кредит = -3000
        """
        # Начальные балансы
        created_accounts["asset"].balance = Decimal("10000.00")
        created_accounts["liability"].balance = Decimal("5000.00")
        db_session.commit()

        service = TransactionService(db_session, mock_users_client)

        transaction_data = TransactionCreate(
            company_id=sample_company_id,
            transaction_date=date.today(),
            debit_account_id=created_accounts["liability"].id,
            credit_account_id=created_accounts["asset"].id,
            amount=Decimal("3000.00"),
            description="Оплата поставщику",
        )

        service.create_transaction(transaction_data)

        db_session.refresh(created_accounts["asset"])
        db_session.refresh(created_accounts["liability"])

        assert created_accounts["asset"].balance == Decimal("7000.00")  # 10000 - 3000
        assert created_accounts["liability"].balance == Decimal(
            "2000.00"
        )  # 5000 - 3000


class TestTransactionDelete:
    """Тесты удаления проводок c откатом балансов"""

    def test_delete_transaction_rollbacks_balances(
        self, db_session, created_accounts, sample_company_id, mock_users_client
    ):
        """При удалении проводки балансы откатываются"""
        service = TransactionService(db_session, mock_users_client)

        # Создаём проводку
        transaction_data = TransactionCreate(
            company_id=sample_company_id,
            transaction_date=date.today(),
            debit_account_id=created_accounts["asset"].id,
            credit_account_id=created_accounts["revenue"].id,
            amount=Decimal("10000.00"),
            description="Тест",
        )

        result = service.create_transaction(transaction_data)
        transaction_id = result["id"]

        # Проверяем балансы после создания
        db_session.refresh(created_accounts["asset"])
        db_session.refresh(created_accounts["revenue"])

        assert created_accounts["asset"].balance == Decimal("10000.00")
        assert created_accounts["revenue"].balance == Decimal("10000.00")

        # Удаляем проводку
        service.delete_transaction(transaction_id)

        # Проверяем, что балансы вернулись к нулю
        db_session.refresh(created_accounts["asset"])
        db_session.refresh(created_accounts["revenue"])

        assert created_accounts["asset"].balance == Decimal("0.00")
        assert created_accounts["revenue"].balance == Decimal("0.00")
