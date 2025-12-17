"""Сервис для работы c проводками"""

from datetime import date
from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.repositories.account_repository import AccountRepository
from app.repositories.transaction_repository import TransactionRepository
from app.schemas.accounting import TransactionCreate
from shared.clients.users_client import UsersClient
from shared.utils.exceptions import NotFoundError, ValidationError
from shared.utils.logger import get_logger

logger = get_logger(__name__)


class TransactionService:
    """Сервис для бизнес-логики работы c проводками"""

    def __init__(self, db: Session, users_client: UsersClient | None = None):
        self.transaction_repo = TransactionRepository(db)
        self.account_repo = AccountRepository(db)
        self.users_client = users_client or UsersClient()

    def create_transaction(self, transaction_data: TransactionCreate) -> dict:
        """Создать новую проводку"""
        # Валидируем существование компании через HTTP клиент
        try:
            self.users_client.validate_company(transaction_data.company_id)
        except Exception as e:
            # Если это уже ValidationError или NotFoundError, пробрасываем дальше
            if isinstance(e, (ValidationError, NotFoundError)):
                raise
            # Иначе оборачиваем в ValidationError
            raise ValidationError(
                f"Failed to validate company: {e!s}",
                field="company_id",
            ) from e

        # Проверяем, что счета существуют и принадлежат той же компании
        debit_account = self.account_repo.get_by_id(transaction_data.debit_account_id)
        if not debit_account:
            raise NotFoundError("Debit Account", str(transaction_data.debit_account_id))

        credit_account = self.account_repo.get_by_id(transaction_data.credit_account_id)
        if not credit_account:
            raise NotFoundError(
                "Credit Account", str(transaction_data.credit_account_id)
            )

        # Проверяем, что счета принадлежат той же компании
        if debit_account.company_id != transaction_data.company_id:
            raise ValidationError(
                "Debit account belongs to different company", field="debit_account_id"
            )
        if credit_account.company_id != transaction_data.company_id:
            raise ValidationError(
                "Credit account belongs to different company", field="credit_account_id"
            )

        # Проверяем, что счета активны
        if not debit_account.is_active:
            raise ValidationError(
                "Debit account is not active", field="debit_account_id"
            )
        if not credit_account.is_active:
            raise ValidationError(
                "Credit account is not active", field="credit_account_id"
            )

        # Проверяем, что дебет и кредит не один и тот же счет
        if transaction_data.debit_account_id == transaction_data.credit_account_id:
            raise ValidationError(
                "Debit and credit accounts cannot be the same",
                field="credit_account_id",
            )

        # Создаем проводку
        transaction = self.transaction_repo.create(
            company_id=transaction_data.company_id,
            transaction_date=transaction_data.transaction_date,
            debit_account_id=transaction_data.debit_account_id,
            credit_account_id=transaction_data.credit_account_id,
            amount=transaction_data.amount,
            description=transaction_data.description,
            document_id=transaction_data.document_id,
        )

        # Обновляем балансы счетов в зависимости от типа счета
        # Для ASSET и EXPENSE: дебет увеличивает, кредит уменьшает
        # Для LIABILITY, EQUITY, REVENUE: кредит увеличивает, дебет уменьшает
        from shared.models.accounting import AccountType

        debit_account = self.account_repo.get_by_id(transaction_data.debit_account_id)
        credit_account = self.account_repo.get_by_id(transaction_data.credit_account_id)

        # --- ОБНОВЛЕНИЕ БАЛАНСОВ ---
        logger.warning(
            f"Debit Account: {debit_account.number}, Type: {debit_account.type}, Is instance of AccountType: {isinstance(debit_account.type, AccountType)}"
        )
        logger.warning(
            f"Credit Account: {credit_account.number}, Type: {credit_account.type}, Is instance of AccountType: {isinstance(credit_account.type, AccountType)}"
        )
        # Используем .value для надежного сравнения строк
        # Группы, где Дебет = Плюс, Кредит = Минус
        DEBIT_POSITIVE_TYPES = [AccountType.ASSET.value, AccountType.EXPENSE.value]

        # Группы, где Кредит = Плюс, Дебет = Минус
        CREDIT_POSITIVE_TYPES = [
            AccountType.LIABILITY.value,
            AccountType.EQUITY.value,
            AccountType.REVENUE.value,
        ]

        # Логика для Дебетового счета
        # Приводим тип к строке на случай проблем c Enum
        dt_type = str(
            debit_account.type.value
            if hasattr(debit_account.type, "value")
            else debit_account.type
        )

        if dt_type in DEBIT_POSITIVE_TYPES:
            # Активы/Расходы по Дебету растут
            logger.warning(
                f"Будем увеличивать баланс дебет счета {debit_account.number} на {transaction_data.amount}"
            )
            self.account_repo.update_balance(
                transaction_data.debit_account_id, transaction_data.amount
            )
        else:
            # Пассивы по Дебету уменьшаются
            logger.warning(
                f"Будем уменьшать баланс дебет счета {debit_account.number} на {transaction_data.amount}"
            )
            self.account_repo.update_balance(
                transaction_data.debit_account_id, -transaction_data.amount
            )

        # Логика для Кредитового счета
        ct_type = str(
            credit_account.type.value
            if hasattr(credit_account.type, "value")
            else credit_account.type
        )

        if ct_type in CREDIT_POSITIVE_TYPES:
            # Пассивы по Кредиту растут
            logger.warning(
                f"Будем увеличивать баланс кредит счета {credit_account.number} на {transaction_data.amount}"
            )
            self.account_repo.update_balance(
                transaction_data.credit_account_id, transaction_data.amount
            )
        else:
            # Активы по Кредиту уменьшаются
            logger.warning(
                f"Будем уменьшать баланс кредит счета {credit_account.number} на {transaction_data.amount}"
            )
            self.account_repo.update_balance(
                transaction_data.credit_account_id, -transaction_data.amount
            )

        return {
            "id": transaction.id,
            "company_id": transaction.company_id,
            "transaction_date": transaction.transaction_date,
            "debit_account_id": transaction.debit_account_id,
            "credit_account_id": transaction.credit_account_id,
            "amount": transaction.amount,
            "description": transaction.description,
            "document_id": transaction.document_id,
            "created_at": transaction.created_at,
        }

    def get_transaction(self, transaction_id: UUID) -> dict:
        """Получить проводку по ID"""
        transaction = self.transaction_repo.get_by_id(transaction_id)
        if not transaction:
            raise NotFoundError("Transaction", str(transaction_id))

        return {
            "id": transaction.id,
            "company_id": transaction.company_id,
            "transaction_date": transaction.transaction_date,
            "debit_account_id": transaction.debit_account_id,
            "credit_account_id": transaction.credit_account_id,
            "amount": transaction.amount,
            "description": transaction.description,
            "document_id": transaction.document_id,
            "created_at": transaction.created_at,
            "updated_at": transaction.updated_at,
        }

    def get_company_transactions(
        self,
        company_id: UUID,
        skip: int = 0,
        limit: int = 100,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> list[dict]:
        """Получить все проводки компании"""
        transactions = self.transaction_repo.get_by_company(
            company_id, skip=skip, limit=limit, start_date=start_date, end_date=end_date
        )

        return [
            {
                "id": transaction.id,
                "company_id": company_id,
                "transaction_date": transaction.transaction_date,
                "debit_account_id": transaction.debit_account_id,
                "credit_account_id": transaction.credit_account_id,
                "amount": transaction.amount,
                "description": transaction.description,
                "created_at": transaction.created_at,
            }
            for transaction in transactions
        ]

    def get_account_transactions(
        self, account_id: UUID, skip: int = 0, limit: int = 100
    ) -> list[dict]:
        """Получить все проводки по счету"""
        transactions = self.transaction_repo.get_by_account(
            account_id, skip=skip, limit=limit
        )

        return [
            {
                "id": transaction.id,
                "company_id": transaction.company_id,
                "transaction_date": transaction.transaction_date,
                "debit_account_id": transaction.debit_account_id,
                "credit_account_id": transaction.credit_account_id,
                "amount": transaction.amount,
                "description": transaction.description,
                "created_at": transaction.created_at,
            }
            for transaction in transactions
        ]

    def delete_transaction(self, transaction_id: UUID) -> bool:
        """Удалить проводку (c откатом балансов)"""
        from shared.models.accounting import AccountType

        transaction = self.transaction_repo.get_by_id(transaction_id)
        if not transaction:
            raise NotFoundError("Transaction", str(transaction_id))

        # Получаем счета для определения типа
        debit_account = self.account_repo.get_by_id(transaction.debit_account_id)
        credit_account = self.account_repo.get_by_id(transaction.credit_account_id)

        # Откатываем балансы счетов (обратная операция)
        if debit_account.type in (AccountType.ASSET, AccountType.EXPENSE):
            # Для активов и расходов откатываем дебет
            self.account_repo.update_balance(
                transaction.debit_account_id, -transaction.amount
            )
        else:
            # Для пассивов, капитала и доходов откатываем дебет
            self.account_repo.update_balance(
                transaction.debit_account_id, transaction.amount
            )

        if credit_account.type in (
            AccountType.LIABILITY,
            AccountType.EQUITY,
            AccountType.REVENUE,
        ):
            # Для пассивов, капитала и доходов откатываем кредит
            self.account_repo.update_balance(
                transaction.credit_account_id, -transaction.amount
            )
        else:
            # Для активов и расходов откатываем кредит
            self.account_repo.update_balance(
                transaction.credit_account_id, transaction.amount
            )

        # Удаляем проводку
        return self.transaction_repo.delete(transaction_id)
