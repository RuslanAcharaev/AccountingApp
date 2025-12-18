"""Конфигурация счетов для автоматических проводок"""

from dataclasses import dataclass
from enum import Enum


class StandardAccount(str, Enum):
    """Стандартные номера счетов"""

    # Денежные средства
    BANK = "51"  # Расчётные счета
    CASH = "50"  # Kacca

    # Расчёты
    SUPPLIERS = "60"  # Расчёты c поставщиками
    CUSTOMERS = "62"  # Расчёты c покупателями


@dataclass
class PaymentAccountMapping:
    """Маппинг счетов для платежа"""

    debit_account: str  # Номер счёта дебета
    credit_account: str  # Номер счёта кредита


# Конфигурация корреспонденций для платежей
PAYMENT_ACCOUNT_MAPPINGS = {
    # Входящий платёж
    ("incoming", "bank_transfer"): PaymentAccountMapping(
        debit_account=StandardAccount.BANK,  # Дт 51
        credit_account=StandardAccount.CUSTOMERS,  # Кт 62
    ),
    ("incoming", "cash"): PaymentAccountMapping(
        debit_account=StandardAccount.CASH,  # Дт 50
        credit_account=StandardAccount.CUSTOMERS,  # Кт 62
    ),
    ("incoming", "card"): PaymentAccountMapping(
        debit_account=StandardAccount.BANK,  # Дт 51
        credit_account=StandardAccount.CUSTOMERS,  # Кт 62
    ),
    # Исходящий платёж
    ("outgoing", "bank_transfer"): PaymentAccountMapping(
        debit_account=StandardAccount.SUPPLIERS,  # Дт 60
        credit_account=StandardAccount.BANK,  # Кт 51
    ),
    ("outgoing", "cash"): PaymentAccountMapping(
        debit_account=StandardAccount.SUPPLIERS,  # Дт 60
        credit_account=StandardAccount.CASH,  # Кт 50
    ),
    ("outgoing", "card"): PaymentAccountMapping(
        debit_account=StandardAccount.SUPPLIERS,  # Дт 60
        credit_account=StandardAccount.BANK,  # Кт 51
    ),
}


def get_payment_accounts(
    payment_type: str,
    payment_method: str,
) -> PaymentAccountMapping:
    """
    Получить счета для проводки по платежу.

    Args:
        payment_type: "incoming" или "outgoing"
        payment_method: "bank_transfer", "cash", "card"

    Returns:
        Маппинг счетов
    """
    key = (payment_type, payment_method)

    if key not in PAYMENT_ACCOUNT_MAPPINGS:
        # Fallback на банковский перевод
        key = (payment_type, "bank_transfer")

    return PAYMENT_ACCOUNT_MAPPINGS[key]
