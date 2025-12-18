"""Репозиторий для работы co счетами"""

from decimal import Decimal
from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.account import Account
from shared.models.accounting import AccountType
from shared.utils.exceptions import NotFoundError


class AccountRepository:
    """Репозиторий для CRUD операций co счетами"""

    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        company_id: UUID,
        number: str,
        name: str,
        type: AccountType,
        parent_account_id: Optional[UUID] = None,
    ) -> Account:
        """Создать новый счет"""
        account = Account(
            company_id=company_id,
            number=number,
            name=name,
            type=type,
            parent_account_id=parent_account_id,
            balance=Decimal("0.00"),
        )
        self.db.add(account)
        self.db.commit()
        self.db.refresh(account)
        return account

    def get_by_id(self, account_id: UUID) -> Optional[Account]:
        """Получить счет по ID"""
        return self.db.query(Account).filter(Account.id == account_id).first()

    def get_by_number(self, company_id: UUID, number: str) -> Optional[Account]:
        """Получить счет по номеру и компании"""
        return (
            self.db.query(Account)
            .filter(Account.company_id == company_id, Account.number == number)
            .first()
        )

    def get_by_company(
        self, company_id: UUID, skip: int = 0, limit: int = 100
    ) -> list[Account]:
        """Получить все счета компании"""
        return (
            self.db.query(Account)
            .filter(Account.company_id == company_id)
            .offset(skip)
            .limit(limit)
            .all()
        )

    def get_by_type(
        self, company_id: UUID, type: AccountType, skip: int = 0, limit: int = 100
    ) -> list[Account]:
        """Получить счета компании по типу"""
        return (
            self.db.query(Account)
            .filter(Account.company_id == company_id, Account.type == type)
            .offset(skip)
            .limit(limit)
            .all()
        )

    def update(self, account_id: UUID, **kwargs) -> Account:
        """Обновить счет"""
        account = self.get_by_id(account_id)
        if not account:
            raise NotFoundError("Account", str(account_id))

        for key, value in kwargs.items():
            if hasattr(account, key) and value is not None:
                setattr(account, key, value)

        self.db.commit()
        self.db.refresh(account)
        return account

    def update_balance(self, account_id: UUID, amount: Decimal) -> Account:
        """Обновить баланс счета (добавить сумму)"""
        account = self.get_by_id(account_id)
        if not account:
            raise NotFoundError("Account", str(account_id))

        account.balance += amount
        self.db.commit()
        self.db.refresh(account)
        return account

    def delete(self, account_id: UUID) -> bool:
        """Удалить счет"""
        account = self.get_by_id(account_id)
        if not account:
            raise NotFoundError("Account", str(account_id))

        self.db.delete(account)
        self.db.commit()
        return True
