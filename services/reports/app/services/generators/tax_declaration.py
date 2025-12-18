"""Генератор налоговой декларации (YCH 6%)"""

from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from uuid import UUID

from app.services.generators.base import BaseReportGenerator
from shared.clients.accounting_client import AccountingClient, get_accounting_client
from shared.clients.payments_client import PaymentsClient, get_payments_client
from shared.clients.users_client import UsersClient
from shared.utils.logger import get_logger

logger = get_logger(__name__)


class TaxSystem:
    """Системы налогообложения"""

    USN_INCOME = "usn_income"  # YCH 6% (доходы)
    USN_INCOME_EXPENSE = "usn_income_expense"  # YCH 15% (доходы минус расходы)
    OSNO = "osno"  # Общая система


TAX_RATES = {
    TaxSystem.USN_INCOME: Decimal("0.06"),  # 6%
    TaxSystem.USN_INCOME_EXPENSE: Decimal("0.15"),  # 15%
}


class TaxDeclarationGenerator(BaseReportGenerator):
    """
    Генератор налоговой декларации.

    Поддерживает YCH 6% (доходы).
    Данные берутся из входящих платежей за период.
    """

    def __init__(
        self,
        payments_client: PaymentsClient | None = None,
        accounting_client: AccountingClient | None = None,
        users_client: UsersClient | None = None,
    ):
        self.payments_client = payments_client or get_payments_client()
        self.accounting_client = accounting_client or get_accounting_client()
        self.users_client = users_client or UsersClient()

    @property
    def report_type(self) -> str:
        return "tax_declaration"

    def generate(
        self,
        company_id: str,
        period_from: datetime,
        period_to: datetime,
    ) -> dict[str, Any]:
        """
        Сгенерировать налоговую декларацию.

        Для YCH 6%:
        - Доходы = сумма входящих платежей co статусом "completed"
        - Налог = Доходы x 6%
        """
        self.validate_period(period_from, period_to)

        # Получаем информацию o компании
        company_info = self._get_company_info(UUID(company_id))
        tax_system = company_info["tax_system"] or TaxSystem.USN_INCOME

        if tax_system not in TAX_RATES:
            logger.warning(f"Unsupported tax system: {tax_system}, using USN 6%")
            tax_system = TaxSystem.USN_INCOME

        tax_rate = TAX_RATES[tax_system]

        # Получаем входящие платежи за период
        income_data = self._calculate_income(
            company_id=UUID(company_id),
            date_from=period_from.date()
            if hasattr(period_from, "date")
            else period_from,
            date_to=period_to.date() if hasattr(period_to, "date") else period_to,
        )

        # Считаем налог
        total_income = income_data["total_income"]
        tax_amount = (total_income * tax_rate).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

        # Определяем период (квартал/год)
        period_info = self._get_period_info(period_from, period_to)

        return {
            # Метаданные
            "declaration_type": tax_system,
            "tax_system_name": self._get_tax_system_name(tax_system),
            "period_from": period_from.isoformat(),
            "period_to": period_to.isoformat(),
            "period_name": period_info["name"],
            "period_code": period_info["code"],
            # Данные компании
            "company_id": company_id,
            "company_name": company_info["name"] or "",
            "company_inn": company_info["inn"] or "",
            # Расчёт налога
            "income": {
                "total": str(total_income),
                "payments_count": income_data["payments_count"],
                "breakdown": income_data["breakdown"],
            },
            "tax_calculation": {
                "tax_base": str(total_income),
                "tax_rate": str(tax_rate * 100),  # B процентах
                "tax_rate_decimal": str(tax_rate),
                "tax_amount": str(tax_amount),
            },
            # Статус
            "status": "draft",
            "submission_id": None,
            "submitted_at": None,
        }

    def _get_company_info(self, company_id: UUID) -> dict[str, Any]:
        """Получить информацию o компании"""
        try:
            # Используем UsersClient для получения данных компании
            company = self.users_client.get_company(company_id)
            if company:
                return {
                    "name": company.name,
                    "inn": company.inn,
                    "tax_system": TaxSystem.USN_INCOME,
                }
        except Exception as e:
            logger.warning(f"Failed to get company info: {e}")

        return {
            "name": "Unknown",
            "inn": "",
            "tax_system": TaxSystem.USN_INCOME,
        }

    def _calculate_income(
        self,
        company_id: UUID,
        date_from: date,
        date_to: date,
    ) -> dict[str, Any]:
        """
        Рассчитать доходы на основе входящих платежей.
        """
        # Получаем входящие платежи
        payments_data = self.payments_client.get_payments(
            company_id=company_id,
            payment_type="incoming",
            status="completed",
            date_from=date_from,
            date_to=date_to,
        )

        payments = payments_data.get("items", [])

        # Группируем по месяцам
        monthly_income: dict[str, Decimal] = {}
        total_income = Decimal("0")

        for payment in payments:
            amount = Decimal(str(payment.get("amount", 0)))
            payment_date = payment.get("payment_date", "")

            # Извлекаем месяц
            if payment_date:
                try:
                    month_key = payment_date[:7]  # "2024-01"
                    monthly_income[month_key] = (
                        monthly_income.get(month_key, Decimal("0")) + amount
                    )
                except (ValueError, IndexError):
                    pass

            total_income += amount

        # Формируем breakdown
        breakdown = [
            {"month": month, "amount": str(amount)}
            for month, amount in sorted(monthly_income.items())
        ]

        return {
            "total_income": total_income,
            "payments_count": len(payments),
            "breakdown": breakdown,
        }

    def _get_period_info(
        self,
        period_from: datetime,
        period_to: datetime,
    ) -> dict[str, str]:
        """Определить период отчётности"""
        year = period_from.year
        month_from = period_from.month
        month_to = period_to.month

        # Определяем квартал или год
        if month_from == 1 and month_to == 3:
            return {"name": f"1 квартал {year}", "code": f"Q1-{year}"}
        elif month_from == 1 and month_to == 6:
            return {"name": f"Полугодие {year}", "code": f"H1-{year}"}
        elif month_from == 1 and month_to == 9:
            return {"name": f"9 месяцев {year}", "code": f"9M-{year}"}
        elif month_from == 1 and month_to == 12:
            return {"name": f"Год {year}", "code": f"Y-{year}"}
        else:
            return {
                "name": f"{period_from.strftime('%d.%m.%Y')} - {period_to.strftime('%d.%m.%Y')}",
                "code": f"CUSTOM-{year}",
            }

    def _get_tax_system_name(self, tax_system: str) -> str:
        """Получить название системы налогообложения"""
        names = {
            TaxSystem.USN_INCOME: "YCH (доходы, 6%)",
            TaxSystem.USN_INCOME_EXPENSE: "YCH (доходы минус расходы, 15%)",
            TaxSystem.OSNO: "Общая система налогообложения",
        }
        return names.get(tax_system, tax_system)
