"""Сервис для работы co счетами"""

from decimal import Decimal
from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.repositories.account_repository import AccountRepository
from app.schemas.accounting import AccountCreate, AccountUpdate
from shared.clients.users_client import UsersClient
from shared.models.accounting import AccountType
from shared.utils.exceptions import NotFoundError, ValidationError


class AccountService:
    """Сервис для бизнес-логики работы co счетами"""

    def __init__(self, db: Session, users_client: UsersClient | None = None):
        self.repository = AccountRepository(db)
        self.users_client = users_client or UsersClient()

    def create_account(self, account_data: AccountCreate) -> dict:
        """Создать новый счет"""
        # Валидируем существование компании через HTTP клиент
        try:
            self.users_client.validate_company(account_data.company_id)
        except Exception as e:
            # Если это уже ValidationError или NotFoundError, пробрасываем дальше
            if isinstance(e, (ValidationError, NotFoundError)):
                raise
            # Иначе оборачиваем в ValidationError
            raise ValidationError(
                f"Failed to validate company: {e!s}",
                field="company_id",
            ) from e

        # Проверяем, не существует ли уже счет c таким номером в компании
        existing_account = self.repository.get_by_number(
            account_data.company_id, account_data.number
        )
        if existing_account:
            raise ValidationError(
                f"Account with number {account_data.number} already exists for this company",
                field="number",
            )

        # Проверяем родительский счет, если указан
        if account_data.parent_account_id:
            parent_account = self.repository.get_by_id(account_data.parent_account_id)
            if not parent_account:
                raise NotFoundError(
                    "Parent Account", str(account_data.parent_account_id)
                )
            if parent_account.company_id != account_data.company_id:
                raise ValidationError(
                    "Parent account belongs to different company",
                    field="parent_account_id",
                )

        # Создаем счет
        account = self.repository.create(
            company_id=account_data.company_id,
            number=account_data.number,
            name=account_data.name,
            type=account_data.type,
            parent_account_id=account_data.parent_account_id,
        )

        return {
            "id": account.id,
            "company_id": account.company_id,
            "number": account.number,
            "name": account.name,
            "type": account.type,
            "parent_account_id": account.parent_account_id,
            "balance": account.balance,
            "is_active": account.is_active,
            "created_at": account.created_at,
        }

    def get_account(self, account_id: UUID) -> dict:
        """Получить счет по ID"""
        account = self.repository.get_by_id(account_id)
        if not account:
            raise NotFoundError("Account", str(account_id))

        return {
            "id": account.id,
            "company_id": account.company_id,
            "number": account.number,
            "name": account.name,
            "type": account.type,
            "parent_account_id": account.parent_account_id,
            "balance": account.balance,
            "is_active": account.is_active,
            "created_at": account.created_at,
            "updated_at": account.updated_at,
        }

    def update_account(self, account_id: UUID, account_data: AccountUpdate) -> dict:
        """Обновить счет"""
        update_data = account_data.model_dump(exclude_unset=True)

        # Если обновляется номер, проверяем уникальность
        if "number" in update_data:
            account = self.repository.get_by_id(account_id)
            if not account:
                raise NotFoundError("Account", str(account_id))

            existing_account = self.repository.get_by_number(
                account.company_id, update_data["number"]
            )
            if existing_account and existing_account.id != account_id:
                raise ValidationError(
                    f"Account with number {update_data['number']} already exists",
                    field="number",
                )

        account = self.repository.update(account_id, **update_data)

        return {
            "id": account.id,
            "company_id": account.company_id,
            "number": account.number,
            "name": account.name,
            "type": account.type,
            "parent_account_id": account.parent_account_id,
            "balance": account.balance,
            "is_active": account.is_active,
            "updated_at": account.updated_at,
        }

    def delete_account(self, account_id: UUID) -> bool:
        """Удалить счет"""
        return self.repository.delete(account_id)

    def get_company_accounts(
        self,
        company_id: UUID,
        skip: int = 0,
        limit: int = 100,
        account_type: Optional[AccountType] = None,
    ) -> list[dict]:
        """Получить все счета компании"""
        if account_type:
            accounts = self.repository.get_by_type(
                company_id, account_type, skip=skip, limit=limit
            )
        else:
            accounts = self.repository.get_by_company(
                company_id, skip=skip, limit=limit
            )

        return [
            {
                "id": account.id,
                "company_id": account.company_id,
                "number": account.number,
                "name": account.name,
                "type": account.type,
                "balance": account.balance,
                "is_active": account.is_active,
                "created_at": account.created_at,
            }
            for account in accounts
        ]

    def calculate_balance(self, account_id: UUID) -> Decimal:
        """
        Рассчитать баланс счета на основе всех проводок.

        Баланс рассчитывается как:
        - Для счетов типа ASSET, EXPENSE: дебет увеличивает, кредит уменьшает
        - Для счетов типа LIABILITY, EQUITY, REVENUE: кредит увеличивает, дебет уменьшает
        """
        from app.repositories.transaction_repository import TransactionRepository

        account = self.repository.get_by_id(account_id)
        if not account:
            raise NotFoundError("Account", str(account_id))

        # Получаем все транзакции по счету
        transaction_repo = TransactionRepository(self.repository.db)
        transactions = transaction_repo.get_by_account(account_id, skip=0, limit=10000)

        # Рассчитываем баланс на основе транзакций
        balance = Decimal("0.00")

        for transaction in transactions:
            if transaction.debit_account_id == account_id:
                # Счет в дебете - увеличиваем баланс для активов и расходов
                if account.type in (AccountType.ASSET, AccountType.EXPENSE):
                    balance += transaction.amount
                else:
                    balance -= transaction.amount
            elif transaction.credit_account_id == account_id:
                # Счет в кредите - увеличиваем баланс для пассивов, капитала и доходов
                if account.type in (
                    AccountType.LIABILITY,
                    AccountType.EQUITY,
                    AccountType.REVENUE,
                ):
                    balance += transaction.amount
                else:
                    balance -= transaction.amount

        return balance

    def recalculate_balance(self, account_id: UUID) -> dict:
        """
        Пересчитать и обновить баланс счета на основе всех транзакций.

        Returns:
            dict c обновленным балансом
        """
        new_balance = self.calculate_balance(account_id)
        account = self.repository.update(account_id, balance=new_balance)

        return {
            "id": account.id,
            "number": account.number,
            "name": account.name,
            "balance": account.balance,
            "recalculated": True,
        }
