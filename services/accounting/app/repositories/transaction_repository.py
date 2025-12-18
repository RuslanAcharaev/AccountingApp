"""Репозиторий для работы c проводками"""

from datetime import date
from decimal import Decimal
from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.transaction import Transaction
from shared.utils.exceptions import NotFoundError


class TransactionRepository:
    """Репозиторий для CRUD операций c проводками"""

    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        company_id: UUID,
        transaction_date: date,
        debit_account_id: UUID,
        credit_account_id: UUID,
        amount: Decimal,
        description: str,
        document_id: Optional[UUID] = None,
    ) -> Transaction:
        """Создать новую проводку"""
        transaction = Transaction(
            company_id=company_id,
            transaction_date=transaction_date,
            debit_account_id=debit_account_id,
            credit_account_id=credit_account_id,
            amount=amount,
            description=description,
            document_id=document_id,
        )
        self.db.add(transaction)
        self.db.commit()
        self.db.refresh(transaction)
        return transaction

    def get_by_id(self, transaction_id: UUID) -> Optional[Transaction]:
        """Получить проводку по ID"""
        return (
            self.db.query(Transaction).filter(Transaction.id == transaction_id).first()
        )

    def get_by_company(
        self,
        company_id: UUID,
        skip: int = 0,
        limit: int = 100,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> list[Transaction]:
        """Получить все проводки компании"""
        query = self.db.query(Transaction).filter(Transaction.company_id == company_id)

        if start_date:
            query = query.filter(Transaction.transaction_date >= start_date)
        if end_date:
            query = query.filter(Transaction.transaction_date <= end_date)

        return (
            query.order_by(Transaction.transaction_date.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )

    def get_by_account(
        self,
        account_id: UUID,
        skip: int = 0,
        limit: int = 100,
    ) -> list[Transaction]:
        """Получить все проводки по счету (дебет или кредит)"""
        return (
            self.db.query(Transaction)
            .filter(
                (Transaction.debit_account_id == account_id)
                | (Transaction.credit_account_id == account_id)
            )
            .order_by(Transaction.transaction_date.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )

    def update(self, transaction_id: UUID, **kwargs) -> Transaction:
        """Обновить проводку"""
        transaction = self.get_by_id(transaction_id)
        if not transaction:
            raise NotFoundError("Transaction", str(transaction_id))

        for key, value in kwargs.items():
            if hasattr(transaction, key) and value is not None:
                setattr(transaction, key, value)

        self.db.commit()
        self.db.refresh(transaction)
        return transaction

    def delete(self, transaction_id: UUID) -> bool:
        """Удалить проводку"""
        transaction = self.get_by_id(transaction_id)
        if not transaction:
            raise NotFoundError("Transaction", str(transaction_id))

        self.db.delete(transaction)
        self.db.commit()
        return True

    def find_by_description_contains(
        self,
        company_id: UUID,
        search_text: str,
    ) -> Optional[Transaction]:
        """Найти проводку по описанию, содержащему текст"""
        return (
            self.db.query(Transaction)
            .filter(
                Transaction.company_id == company_id,
                Transaction.description.ilike(f"%{search_text}%"),
            )
            .first()
        )
