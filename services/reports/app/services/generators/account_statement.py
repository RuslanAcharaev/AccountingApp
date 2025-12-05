"""Генератор карточки счета"""

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from app.services.generators.base import BaseReportGenerator
from shared.clients.accounting_client import AccountingClient, get_accounting_client
from shared.utils.logger import get_logger

logger = get_logger(__name__)


class AccountStatementGenerator(BaseReportGenerator):
    """Генератор карточки счета"""

    def __init__(self, accounting_client: AccountingClient | None = None):
        self.accounting_client = accounting_client or get_accounting_client()

    @property
    def report_type(self) -> str:
        return "account_statement"

    def generate(
        self,
        company_id: str,
        period_from: datetime,
        period_to: datetime,
        account_id: str | None = None,
    ) -> dict[str, Any]:
        """
        Сгенерировать карточку счета.

        Структура:
        - Информация o счете
        - Начальное сальдо
        - Список операций c нарастающим итогом
        - Конечное сальдо
        """
        self.validate_period(period_from, period_to)

        if not account_id:
            raise ValueError("account_id is required for account statement")

        # Получаем информацию o счете
        account = self.accounting_client.get_account(UUID(account_id))
        if not account:
            raise ValueError(f"Account {account_id} not found")

        # Получаем транзакции по счету
        transactions = self.accounting_client.get_transactions(
            company_id=UUID(company_id),
            account_id=UUID(account_id),
            date_from=period_from.isoformat(),
            date_to=period_to.isoformat(),
        )

        # Рассчитываем начальное сальдо
        current_balance = Decimal(str(account.get("balance", 0)))
        total_debit = sum(
            Decimal(str(tx.get("amount", 0)))
            for tx in transactions
            if tx.get("type", "").lower() == "debit"
        )
        total_credit = sum(
            Decimal(str(tx.get("amount", 0)))
            for tx in transactions
            if tx.get("type", "").lower() == "credit"
        )
        opening_balance = current_balance - total_debit + total_credit

        # Формируем строки c нарастающим итогом
        rows = []
        running_balance = opening_balance

        # Сортируем транзакции по дате
        sorted_transactions = sorted(
            transactions,
            key=lambda x: x.get("transaction_date", ""),
        )

        for tx in sorted_transactions:
            amount = Decimal(str(tx.get("amount", 0)))
            tx_type = tx.get("type", "").lower()

            if tx_type == "debit":
                debit = amount
                credit = Decimal("0")
                running_balance += amount
            else:
                debit = Decimal("0")
                credit = amount
                running_balance -= amount

            row = {
                "date": tx.get("transaction_date"),
                "document_number": tx.get("document_number"),
                "description": tx.get("description", ""),
                "debit": str(debit),
                "credit": str(credit),
                "balance": str(running_balance),
            }
            rows.append(row)

        return {
            "account_id": account_id,
            "account_number": account.get("number", ""),
            "account_name": account.get("name", ""),
            "account_type": account.get("type", ""),
            "period_from": period_from.isoformat(),
            "period_to": period_to.isoformat(),
            "opening_balance": str(opening_balance),
            "closing_balance": str(running_balance),
            "total_debit": str(total_debit),
            "total_credit": str(total_credit),
            "rows": rows,
            "row_count": len(rows),
        }
