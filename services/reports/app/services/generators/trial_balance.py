"""Генератор оборотно-сальдовой ведомости"""

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from app.services.generators.base import BaseReportGenerator
from shared.clients.accounting_client import AccountingClient, get_accounting_client
from shared.utils.logger import get_logger

logger = get_logger(__name__)


class TrialBalanceGenerator(BaseReportGenerator):
    """Генератор оборотно-сальдовой ведомости"""

    def __init__(self, accounting_client: AccountingClient | None = None):
        self.accounting_client = accounting_client or get_accounting_client()

    @property
    def report_type(self) -> str:
        return "trial_balance"

    def generate(
        self,
        company_id: str,
        period_from: datetime,
        period_to: datetime,
    ) -> dict[str, Any]:
        """
        Сгенерировать оборотно-сальдовую ведомость.

        Структура OCB:
        - Счет
        - Сальдо на начало (дебет/кредит)
        - Обороты за период (дебет/кредит)
        - Сальдо на конец (дебет/кредит)
        """
        self.validate_period(period_from, period_to)

        # Получаем счета компании
        accounts = self.accounting_client.get_accounts(UUID(company_id))

        if not accounts:
            logger.warning(f"No accounts found for company {company_id}")
            return self._empty_result(period_from, period_to)

        # Получаем транзакции за период
        transactions = self.accounting_client.get_transactions(
            company_id=UUID(company_id),
            date_from=period_from.isoformat(),
            date_to=period_to.isoformat(),
        )

        # Группируем транзакции по счетам
        account_turnovers = self._calculate_turnovers(transactions)

        # Формируем строки отчета
        rows = []
        totals = self._empty_totals()

        for account in accounts:
            account_id = account.get("id")
            turnovers = account_turnovers.get(
                account_id,
                {
                    "debit": Decimal("0"),
                    "credit": Decimal("0"),
                },
            )

            # Текущий баланс счета
            current_balance = Decimal(str(account.get("balance", 0)))

            # Обороты за период
            turnover_debit = turnovers["debit"]
            turnover_credit = turnovers["credit"]

            # Начальное сальдо (упрощенно: текущее - обороты)
            opening_balance = current_balance - turnover_debit + turnover_credit
            closing_balance = current_balance

            # Распределяем по дебету/кредиту
            account_type = account.get("type", "").lower()

            opening_debit, opening_credit = self._split_balance(
                opening_balance, account_type
            )
            closing_debit, closing_credit = self._split_balance(
                closing_balance, account_type
            )

            # Пропускаем нулевые строки
            if all(
                v == 0
                for v in [
                    opening_debit,
                    opening_credit,
                    turnover_debit,
                    turnover_credit,
                    closing_debit,
                    closing_credit,
                ]
            ):
                continue

            row = {
                "account_id": account_id,
                "account_number": account.get("number", ""),
                "account_name": account.get("name", ""),
                "account_type": account.get("type", ""),
                "opening_debit": str(opening_debit),
                "opening_credit": str(opening_credit),
                "turnover_debit": str(turnover_debit),
                "turnover_credit": str(turnover_credit),
                "closing_debit": str(closing_debit),
                "closing_credit": str(closing_credit),
            }
            rows.append(row)

            # Накапливаем итоги
            totals["opening_debit"] += opening_debit
            totals["opening_credit"] += opening_credit
            totals["turnover_debit"] += turnover_debit
            totals["turnover_credit"] += turnover_credit
            totals["closing_debit"] += closing_debit
            totals["closing_credit"] += closing_credit

        # Сортируем по номеру счета
        rows.sort(key=lambda x: x.get("account_number", ""))

        return {
            "period_from": period_from.isoformat(),
            "period_to": period_to.isoformat(),
            "rows": rows,
            "totals": {k: str(v) for k, v in totals.items()},
            "row_count": len(rows),
        }

    def _calculate_turnovers(
        self,
        transactions: list[dict[str, Any]],
    ) -> dict[str, dict[str, Decimal]]:
        """
        Рассчитать обороты по счетам.

        Каждая транзакция имеет:
        - debit_account_id: счёт, который дебетуется
        - credit_account_id: счёт, который кредитуется
        - amount: сумма операции
        """
        turnovers: dict[str, dict[str, Decimal]] = {}

        for tx in transactions:
            amount = Decimal(str(tx.get("amount", 0)))

            # Обрабатываем дебетовую сторону
            debit_account_id = tx.get("debit_account_id")
            if debit_account_id:
                if debit_account_id not in turnovers:
                    turnovers[debit_account_id] = {
                        "debit": Decimal("0"),
                        "credit": Decimal("0"),
                    }
                turnovers[debit_account_id]["debit"] += amount

            # Обрабатываем кредитовую сторону
            credit_account_id = tx.get("credit_account_id")
            if credit_account_id:
                if credit_account_id not in turnovers:
                    turnovers[credit_account_id] = {
                        "debit": Decimal("0"),
                        "credit": Decimal("0"),
                    }
                turnovers[credit_account_id]["credit"] += amount

        return turnovers

    def _split_balance(
        self, balance: Decimal, account_type: str
    ) -> tuple[Decimal, Decimal]:
        """
        Разделить баланс на дебет и кредит.

        Активные счета (asset, expense): положительный баланс = дебет
        Пассивные счета (liability, equity, revenue): положительный баланс = кредит
        """
        # Активные счета: дебетовое сальдо при положительном балансе
        active_types = {"asset", "expense"}
        # Пассивные счета: кредитовое сальдо при положительном балансе
        passive_types = {"liability", "equity", "revenue"}

        if account_type in active_types:
            # Для активных: положительный = дебет, отрицательный = кредит
            if balance >= 0:
                return balance, Decimal("0")
            else:
                return Decimal("0"), abs(balance)
        elif account_type in passive_types:
            # Для пассивных: положительный = кредит, отрицательный = дебет
            if balance >= 0:
                return Decimal("0"), balance
            else:
                return abs(balance), Decimal("0")
        else:
            # Неизвестный тип — по умолчанию как активный
            if balance >= 0:
                return balance, Decimal("0")
            else:
                return Decimal("0"), abs(balance)

    def _empty_totals(self) -> dict[str, Decimal]:
        """Пустые итоги"""
        return {
            "opening_debit": Decimal("0"),
            "opening_credit": Decimal("0"),
            "turnover_debit": Decimal("0"),
            "turnover_credit": Decimal("0"),
            "closing_debit": Decimal("0"),
            "closing_credit": Decimal("0"),
        }

    def _empty_result(
        self,
        period_from: datetime,
        period_to: datetime,
    ) -> dict[str, Any]:
        """Пустой результат"""
        return {
            "period_from": period_from.isoformat(),
            "period_to": period_to.isoformat(),
            "rows": [],
            "totals": {k: "0" for k in self._empty_totals()},
            "row_count": 0,
        }
