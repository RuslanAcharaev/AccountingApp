"""
Fixtures для интеграционных тестов.

Интеграционные тесты работают через API Gateway,
все сервисы должны быть запущены.
"""

import asyncio
import os
import time
from decimal import Decimal
from typing import Any, AsyncGenerator

import httpx
import pytest
import pytest_asyncio

# URL API Gateway
GATEWAY_URL = os.getenv("GATEWAY_URL", "http://localhost:8080")

# Таймауты
REQUEST_TIMEOUT = 30.0
KAFKA_WAIT_TIMEOUT = int(os.getenv("KAFKA_WAIT_TIMEOUT", "10"))

# Таймауты для банка (2 сек обработка + Kafka propagation)
BANK_PROCESSING_TIMEOUT = 8


class IntegrationContext:
    """
    Контекст для хранения данных между тестами.

    Имя без префикса "Test" чтобы pytest не пытался
    собрать ero как тест-класс.
    """

    def __init__(self):
        # Компания
        self.company_id: str | None = None
        self.company_inn: str | None = None
        self.accounts: dict[str, str] = {}

        # Проводки
        self.transaction_id: str | None = None

        # Платежи
        self.payment_id: str | None = None
        self.payment_ids: list[str] = []
        self.payment_status: str | None = None

        # Отчёты и налоговые декларации
        self.report_id: str | None = None
        self.report_status: str | None = None
        self.total_income: Decimal | None = None
        self.tax_amount: Decimal | None = None

        # ФНС
        self.fns_submission_id: str | None = None
        self.fns_status: str | None = None
        self.fns_result: dict[str, Any] | None = None

    def reset(self):
        """Сбросить контекст"""
        self.__init__()


# Глобальный контекст для модуля
_module_contexts: dict[str, IntegrationContext] = {}


@pytest.fixture(scope="module")
def test_context(request) -> IntegrationContext:
    """Контекст, разделяемый между тестами модуля"""
    module_name = request.module.__name__
    if module_name not in _module_contexts:
        _module_contexts[module_name] = IntegrationContext()
    return _module_contexts[module_name]


@pytest.fixture(scope="module")
def unique_suffix() -> str:
    """Уникальный суффикс для тестовых данных"""
    return str(int(time.time()))[-8:]


@pytest_asyncio.fixture(scope="function")
async def api_client() -> AsyncGenerator[httpx.AsyncClient, None]:
    """
    HTTP клиент для запросов к API Gateway.

    Scope="function" чтобы избежать проблем c event loop.
    """
    async with httpx.AsyncClient(
        base_url=GATEWAY_URL,
        timeout=REQUEST_TIMEOUT,
    ) as client:
        yield client


async def wait_for_kafka_processing(seconds: float = KAFKA_WAIT_TIMEOUT):
    """
    Ожидание обработки событий через Kafka.
    """
    await asyncio.sleep(seconds)


async def wait_for_bank_processing(seconds: float = BANK_PROCESSING_TIMEOUT):
    """
    Ожидание обработки платежа банком.

    Включает:
    - 2 сек задержка в BankAdapter
    - Время на Kafka propagation
    - Время на webhook обработку
    """
    await asyncio.sleep(seconds)


def generate_unique_inn(suffix: str) -> str:
    """Генерировать уникальный ИНН для тестов"""
    base = "77" + suffix
    return base.ljust(10, "0")[:10]


async def poll_payment_status(
    client: httpx.AsyncClient,
    payment_id: str,
    expected_statuses: list[str],
    timeout: float = 15.0,
    interval: float = 1.0,
) -> dict | None:
    """
    Polling статуса платежа до достижения ожидаемого состояния.

    Args:
        client: HTTP клиент
        payment_id: ID платежа
        expected_statuses: Список ожидаемых статусов
        timeout: Максимальное время ожидания
        interval: Интервал между запросами

    Returns:
        Данные платежа или None если таймаут
    """
    start_time = time.time()

    while time.time() - start_time < timeout:
        response = await client.get(
            f"/api/v1/payments/{payment_id}",
            headers={"cache-control": "no-cache"},
        )

        if response.status_code == 200:
            data = response.json()
            if data.get("status") in expected_statuses:
                return data

        await asyncio.sleep(interval)

    return None


async def poll_report_status(
    client: httpx.AsyncClient,
    report_id: str,
    expected_statuses: list[str],
    timeout: float = 30.0,
    interval: float = 2.0,
) -> dict | None:
    """
    Polling статуса отчёта до достижения ожидаемого состояния.

    Args:
        client: HTTP клиент
        report_id: ID отчёта
        expected_statuses: Список ожидаемых статусов
        timeout: Максимальное время ожидания
        interval: Интервал между запросами

    Returns:
        Данные статуса или None если таймаут
    """
    start_time = time.time()

    while time.time() - start_time < timeout:
        response = await client.get(
            f"/api/v1/reports/{report_id}/status",
            headers={"cache-control": "no-cache"},
        )

        if response.status_code == 200:
            data = response.json()
            if data.get("status") in expected_statuses:
                return data

        await asyncio.sleep(interval)

    return None


async def poll_fns_status(
    client: httpx.AsyncClient,
    submission_id: str,
    expected_statuses: list[str],
    timeout: float = 30.0,
    interval: float = 1.5,
) -> dict | None:
    """
    Polling статуса декларации в ФНС.

    Args:
        client: HTTP клиент
        submission_id: ID заявки в ФНС
        expected_statuses: Список ожидаемых статусов
        timeout: Максимальное время ожидания
        interval: Интервал между запросами

    Returns:
        Данные статуса или None если таймаут
    """
    start_time = time.time()

    while time.time() - start_time < timeout:
        response = await client.get(
            f"/api/v1/fns/status/{submission_id}",
            headers={"cache-control": "no-cache"},
        )

        if response.status_code == 200:
            data = response.json()
            if data.get("status") in expected_statuses:
                return data

        await asyncio.sleep(interval)

    return None
