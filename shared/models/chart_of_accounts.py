"""Базовый план счетов для автоматического создания"""

from dataclasses import dataclass
from typing import Optional

from shared.models.accounting import AccountType


@dataclass
class AccountTemplate:
    """Шаблон счёта для создания"""

    number: str
    name: str
    account_type: AccountType
    parent_number: Optional[str] = None
    description: Optional[str] = None


# Базовый план счетов
DEFAULT_CHART_OF_ACCOUNTS: list[AccountTemplate] = [
    # ==================== АКТИВЫ (1-5) ====================
    # Внеоборотные активы
    AccountTemplate(
        number="01",
        name="Основные средства",
        account_type=AccountType.ASSET,
        description="Учёт основных средств",
    ),
    AccountTemplate(
        number="02",
        name="Амортизация основных средств",
        account_type=AccountType.ASSET,
        description="Накопленная амортизация OC",
    ),
    AccountTemplate(
        number="04",
        name="Нематериальные активы",
        account_type=AccountType.ASSET,
    ),
    # Запасы
    AccountTemplate(
        number="10",
        name="Материалы",
        account_type=AccountType.ASSET,
    ),
    AccountTemplate(
        number="41",
        name="Товары",
        account_type=AccountType.ASSET,
    ),
    AccountTemplate(
        number="43",
        name="Готовая продукция",
        account_type=AccountType.ASSET,
    ),
    # Денежные средства
    AccountTemplate(
        number="50",
        name="Kacca",
        account_type=AccountType.ASSET,
        description="Наличные денежные средства",
    ),
    AccountTemplate(
        number="51",
        name="Расчётные счета",
        account_type=AccountType.ASSET,
        description="Денежные средства на расчётных счетах в банках",
    ),
    AccountTemplate(
        number="52",
        name="Валютные счета",
        account_type=AccountType.ASSET,
    ),
    # ==================== РАСЧЁТЫ (6) ====================
    AccountTemplate(
        number="60",
        name="Расчёты c поставщиками и подрядчиками",
        account_type=AccountType.LIABILITY,
        description="Задолженность перед поставщиками",
    ),
    AccountTemplate(
        number="62",
        name="Расчёты c покупателями и заказчиками",
        account_type=AccountType.ASSET,
        description="Дебиторская задолженность покупателей",
    ),
    AccountTemplate(
        number="66",
        name="Расчёты по краткосрочным кредитам и займам",
        account_type=AccountType.LIABILITY,
    ),
    AccountTemplate(
        number="67",
        name="Расчёты по долгосрочным кредитам и займам",
        account_type=AccountType.LIABILITY,
    ),
    # Налоги
    AccountTemplate(
        number="68",
        name="Расчёты по налогам и сборам",
        account_type=AccountType.LIABILITY,
    ),
    AccountTemplate(
        number="68.01",
        name="Налог на прибыль",
        account_type=AccountType.LIABILITY,
        parent_number="68",
    ),
    AccountTemplate(
        number="68.02",
        name="НДС",
        account_type=AccountType.LIABILITY,
        parent_number="68",
    ),
    AccountTemplate(
        number="68.04",
        name="НДФЛ",
        account_type=AccountType.LIABILITY,
        parent_number="68",
    ),
    AccountTemplate(
        number="69",
        name="Расчёты по социальному страхованию",
        account_type=AccountType.LIABILITY,
    ),
    # Расчёты c персоналом
    AccountTemplate(
        number="70",
        name="Расчёты c персоналом по оплате труда",
        account_type=AccountType.LIABILITY,
    ),
    AccountTemplate(
        number="71",
        name="Расчёты c подотчётными лицами",
        account_type=AccountType.ASSET,
    ),
    AccountTemplate(
        number="73",
        name="Расчёты c персоналом по прочим операциям",
        account_type=AccountType.ASSET,
    ),
    AccountTemplate(
        number="76",
        name="Расчёты c разными дебиторами и кредиторами",
        account_type=AccountType.ASSET,
    ),
    # ==================== КАПИТАЛ (8) ====================
    AccountTemplate(
        number="80",
        name="Уставный капитал",
        account_type=AccountType.EQUITY,
    ),
    AccountTemplate(
        number="82",
        name="Резервный капитал",
        account_type=AccountType.EQUITY,
    ),
    AccountTemplate(
        number="84",
        name="Нераспределённая прибыль",
        account_type=AccountType.EQUITY,
    ),
    # ==================== ДОХОДЫ И РАСХОДЫ (9) ====================
    # Продажи
    AccountTemplate(
        number="90",
        name="Продажи",
        account_type=AccountType.REVENUE,
    ),
    AccountTemplate(
        number="90.01",
        name="Выручка",
        account_type=AccountType.REVENUE,
        parent_number="90",
    ),
    AccountTemplate(
        number="90.02",
        name="Себестоимость продаж",
        account_type=AccountType.EXPENSE,
        parent_number="90",
    ),
    AccountTemplate(
        number="90.03",
        name="НДС c продаж",
        account_type=AccountType.EXPENSE,
        parent_number="90",
    ),
    AccountTemplate(
        number="90.09",
        name="Прибыль/убыток от продаж",
        account_type=AccountType.REVENUE,
        parent_number="90",
    ),
    # Прочие доходы и расходы
    AccountTemplate(
        number="91",
        name="Прочие доходы и расходы",
        account_type=AccountType.REVENUE,
    ),
    AccountTemplate(
        number="91.01",
        name="Прочие доходы",
        account_type=AccountType.REVENUE,
        parent_number="91",
    ),
    AccountTemplate(
        number="91.02",
        name="Прочие расходы",
        account_type=AccountType.EXPENSE,
        parent_number="91",
    ),
    AccountTemplate(
        number="99",
        name="Прибыли и убытки",
        account_type=AccountType.EQUITY,
    ),
]


def get_default_accounts() -> list[AccountTemplate]:
    """Получить список счетов для создания"""
    return DEFAULT_CHART_OF_ACCOUNTS.copy()


def get_accounts_for_payments() -> list[str]:
    """Получить номера счетов, необходимых для платежей"""
    return ["50", "51", "60", "62"]
