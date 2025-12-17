"""
Интеграционные тесты: Создание проводок и изменение балансов счетов.

Сценарий:
1. Используем компанию и счета из предыдущего теста
2. Создаём проводку через POST /api/v1/transactions
3. Проверяем, что балансы счетов изменились корректно

Правила изменения балансов:
- ASSET, EXPENSE: дебет (+), кредит (-)
- LIABILITY, EQUITY, REVENUE: кредит (+), дебет (-)
"""

from decimal import Decimal

import httpx
import pytest

from tests.integration.conftest import (
    IntegrationContext,
    generate_unique_inn,
    wait_for_kafka_processing,
)

pytestmark = pytest.mark.integration

headers = {
    "cache-control": "no-cache",
}


class TestTransactionSetup:
    """Подготовка данных для тестов проводок"""

    @pytest.mark.asyncio
    async def test_create_company_for_transactions(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
        unique_suffix: str,
    ):
        """
        Тест 1: Создаём новую компанию для тестов проводок.
        """
        company_data = {
            "name": f"OOO Тест Проводок {unique_suffix}",
            "tax_system": "osno",
            "inn": generate_unique_inn(unique_suffix),
            "director_name": "Петров Пётр Петрович",
            "legal_address": "r. Москва, ул. Бухгалтерская, д. 1",
        }

        response = await api_client.post(
            "/api/v1/companies",
            json=company_data,
        )

        assert response.status_code in (
            200,
            201,
        ), f"Failed to create company: {response.status_code} - {response.text}"

        data = response.json()
        test_context.company_id = data["id"]
        test_context.company_inn = data["inn"]

        print(f"\n✓ Компания создана: {data['name']} (ID: {data['id']})")

    @pytest.mark.asyncio
    async def test_wait_for_accounts_creation(self):
        """Тест 2: Ожидание создания счетов через Kafka."""
        print("\n⏳ Ожидание создания счетов...")
        await wait_for_kafka_processing(5)
        print("✓ Ожидание завершено")

    @pytest.mark.asyncio
    async def test_load_accounts(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """Тест 3: Загружаем созданные счета в контекст."""
        assert test_context.company_id, "Company not created"

        response = await api_client.get(
            f"/api/v1/accounts/company/{test_context.company_id}/accounts",
            headers=headers,
        )

        assert (
            response.status_code == 200
        ), f"Failed to get accounts: {response.status_code} - {response.text}"

        accounts = response.json()
        assert len(accounts) > 0, "No accounts created"

        # Сохраняем счета в контекст
        for account in accounts:
            test_context.accounts[account["number"]] = account["id"]

        print(f"\n✓ Загружено счетов: {len(accounts)}")

        # Проверяем наличие ключевых счетов для тестов
        required = ["51", "62", "60", "90.01"]
        missing = [n for n in required if n not in test_context.accounts]

        if missing:
            pytest.fail(f"Missing required accounts for transaction tests: {missing}")

        print(f"  Ключевые счета для тестов: {required}")


class TestTransactionCreation:
    """Тесты создания проводок"""

    @pytest.mark.asyncio
    async def test_create_transaction_incoming_payment(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """
        Тест 4: Создание проводки — поступление от покупателя.

        Дт 51 (Расчётные счета) — ASSET, увеличивается на 10000
        Кт 62 (Расчёты c покупателями) — ASSET, уменьшается на 10000
        """
        assert test_context.company_id, "Company not created"
        assert "51" in test_context.accounts, "Account 51 not found"
        assert "62" in test_context.accounts, "Account 62 not found"

        from datetime import date

        transaction_data = {
            "company_id": test_context.company_id,
            "transaction_date": date.today().isoformat(),
            "debit_account_id": test_context.accounts["51"],
            "credit_account_id": test_context.accounts["62"],
            "amount": "10000.00",
            "description": "Поступление оплаты от покупателя OOO Ромашка",
        }

        response = await api_client.post(
            "/api/v1/transactions",
            json=transaction_data,
        )

        assert response.status_code in (
            200,
            201,
        ), f"Failed to create transaction: {response.status_code} - {response.text}"

        data = response.json()

        assert "id" in data
        assert Decimal(str(data["amount"])) == Decimal("10000.00")

        # Сохраняем ID проводки
        test_context.transaction_id = data["id"]

        print("\n✓ Проводка создана: Дт 51 Кт 62 на сумму 10000.00")
        print(f"  ID: {data['id']}")

    @pytest.mark.asyncio
    async def test_account_51_balance_increased(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """
        Тест 5: Баланс счёта 51 увеличился на 10000.

        Счёт 51 — ASSET, дебет увеличивает баланс.
        """
        account_id = test_context.accounts.get("51")
        assert account_id, "Account 51 not found"

        response = await api_client.get(
            f"/api/v1/accounts/{account_id}", headers=headers
        )

        assert response.status_code == 200

        account = response.json()
        balance = Decimal(str(account.get("balance", 0)))

        assert balance == Decimal(
            "10000.00"
        ), f"Expected balance 10000.00, got {balance}"

        print(f"\n✓ Баланс счёта 51: {balance} (ожидалось: 10000.00)")

    @pytest.mark.asyncio
    async def test_account_62_balance_decreased(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """
        Тест 6: Баланс счёта 62 уменьшился на 10000.

        Счёт 62 — ASSET, кредит уменьшает баланс.
        """
        account_id = test_context.accounts.get("62")
        assert account_id, "Account 62 not found"

        response = await api_client.get(
            f"/api/v1/accounts/{account_id}", headers=headers
        )

        assert response.status_code == 200

        account = response.json()
        balance = Decimal(str(account.get("balance", 0)))

        assert balance == Decimal(
            "-10000.00"
        ), f"Expected balance -10000.00, got {balance}"

        print(f"\n✓ Баланс счёта 62: {balance} (ожидалось: -10000.00)")


class TestTransactionRevenueRecognition:
    """Тесты проводок признания выручки"""

    @pytest.mark.asyncio
    async def test_create_transaction_revenue(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """
        Тест 7: Создание проводки — признание выручки.

        Дт 62 (Расчёты c покупателями) — ASSET, увеличивается на 15000
        Кт 90.01 (Выручка) — REVENUE, увеличивается на 15000
        """
        assert "62" in test_context.accounts, "Account 62 not found"
        assert "90.01" in test_context.accounts, "Account 90.01 not found"

        from datetime import date

        transaction_data = {
            "company_id": test_context.company_id,
            "transaction_date": date.today().isoformat(),
            "debit_account_id": test_context.accounts["62"],
            "credit_account_id": test_context.accounts["90.01"],
            "amount": "15000.00",
            "description": "Признание выручки по акту №1",
        }

        response = await api_client.post(
            "/api/v1/transactions",
            json=transaction_data,
        )

        assert response.status_code in (
            200,
            201,
        ), f"Failed to create transaction: {response.status_code} - {response.text}"

        print("\n✓ Проводка создана: Дт 62 Кт 90.01 на сумму 15000.00")

    @pytest.mark.asyncio
    async def test_account_62_balance_after_revenue(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """
        Тест 8: Баланс счёта 62 после признания выручки.

        Было: -10000 (от первой проводки)
        Дебет: +15000
        Итого: 5000
        """
        account_id = test_context.accounts.get("62")

        response = await api_client.get(
            f"/api/v1/accounts/{account_id}", headers=headers
        )
        assert response.status_code == 200

        account = response.json()
        balance = Decimal(str(account.get("balance", 0)))

        # -10000 + 15000 = 5000
        assert balance == Decimal("5000.00"), f"Expected balance 5000.00, got {balance}"

        print(f"\n✓ Баланс счёта 62: {balance} (ожидалось: 5000.00)")

    @pytest.mark.asyncio
    async def test_account_90_01_balance(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """
        Тест 9: Баланс счёта 90.01 (Выручка).

        Счёт 90.01 — REVENUE, кредит увеличивает баланс.
        Баланс: 15000
        """
        account_id = test_context.accounts.get("90.01")

        response = await api_client.get(
            f"/api/v1/accounts/{account_id}", headers=headers
        )
        assert response.status_code == 200

        account = response.json()
        balance = Decimal(str(account.get("balance", 0)))

        assert balance == Decimal(
            "15000.00"
        ), f"Expected balance 15000.00, got {balance}"

        print(f"\n✓ Баланс счёта 90.01: {balance} (ожидалось: 15000.00)")


class TestTransactionPaymentToSupplier:
    """Тесты проводок оплаты поставщику"""

    @pytest.mark.asyncio
    async def test_create_transaction_payment_to_supplier(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """
        Тест 10: Создание проводки — оплата поставщику.

        Дт 60 (Расчёты c поставщиками) — LIABILITY, уменьшается на 5000
        Кт 51 (Расчётные счета) — ASSET, уменьшается на 5000
        """
        assert "60" in test_context.accounts, "Account 60 not found"
        assert "51" in test_context.accounts, "Account 51 not found"

        from datetime import date

        transaction_data = {
            "company_id": test_context.company_id,
            "transaction_date": date.today().isoformat(),
            "debit_account_id": test_context.accounts["60"],
            "credit_account_id": test_context.accounts["51"],
            "amount": "5000.00",
            "description": "Оплата поставщику OOO Снабжение",
        }

        response = await api_client.post(
            "/api/v1/transactions",
            json=transaction_data,
        )

        assert response.status_code in (
            200,
            201,
        ), f"Failed to create transaction: {response.status_code} - {response.text}"

        print("\n✓ Проводка создана: Дт 60 Кт 51 на сумму 5000.00")

    @pytest.mark.asyncio
    async def test_account_51_balance_after_payment(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """
        Тест 11: Баланс счёта 51 после оплаты поставщику.

        Было: 10000 (от первой проводки)
        Кредит: -5000
        Итого: 5000
        """
        account_id = test_context.accounts.get("51")

        response = await api_client.get(
            f"/api/v1/accounts/{account_id}", headers=headers
        )
        assert response.status_code == 200

        account = response.json()
        balance = Decimal(str(account.get("balance", 0)))

        assert balance == Decimal("5000.00"), f"Expected balance 5000.00, got {balance}"

        print(f"\n✓ Баланс счёта 51: {balance} (ожидалось: 5000.00)")

    @pytest.mark.asyncio
    async def test_account_60_balance(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """
        Тест 12: Баланс счёта 60 (Поставщики).

        Счёт 60 — LIABILITY, дебет уменьшает баланс.
        Баланс: -5000 (уменьшение долга)
        """
        account_id = test_context.accounts.get("60")

        response = await api_client.get(
            f"/api/v1/accounts/{account_id}", headers=headers
        )
        assert response.status_code == 200

        account = response.json()
        balance = Decimal(str(account.get("balance", 0)))

        assert balance == Decimal(
            "-5000.00"
        ), f"Expected balance -5000.00, got {balance}"

        print(f"\n✓ Баланс счёта 60: {balance} (ожидалось: -5000.00)")


class TestTransactionValidation:
    """Тесты валидации проводок"""

    @pytest.mark.asyncio
    async def test_transaction_same_account_fails(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """
        Тест 13: Нельзя создать проводку c одинаковым дебетом и кредитом.
        """
        from datetime import date

        account_id = test_context.accounts.get("51")

        transaction_data = {
            "company_id": test_context.company_id,
            "transaction_date": date.today().isoformat(),
            "debit_account_id": account_id,
            "credit_account_id": account_id,  # Тот же счёт!
            "amount": "1000.00",
            "description": "Некорректная проводка",
        }

        response = await api_client.post(
            "/api/v1/transactions",
            json=transaction_data,
        )

        assert response.status_code in (
            400,
            422,
        ), f"Expected error for same account, got: {response.status_code}"

        print(
            f"\n✓ Проводка c одинаковым дебетом/кредитом отклонена: {response.status_code}"
        )

    @pytest.mark.asyncio
    async def test_transaction_zero_amount_fails(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """
        Тест 14: Нельзя создать проводку c нулевой суммой.
        """
        from datetime import date

        transaction_data = {
            "company_id": test_context.company_id,
            "transaction_date": date.today().isoformat(),
            "debit_account_id": test_context.accounts["51"],
            "credit_account_id": test_context.accounts["62"],
            "amount": "0.00",
            "description": "Нулевая проводка",
        }

        response = await api_client.post(
            "/api/v1/transactions",
            json=transaction_data,
        )

        assert response.status_code in (
            400,
            422,
        ), f"Expected error for zero amount, got: {response.status_code}"

        print(f"\n✓ Проводка c нулевой суммой отклонена: {response.status_code}")

    @pytest.mark.asyncio
    async def test_transaction_negative_amount_fails(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """
        Тест 15: Нельзя создать проводку c отрицательной суммой.
        """
        from datetime import date

        transaction_data = {
            "company_id": test_context.company_id,
            "transaction_date": date.today().isoformat(),
            "debit_account_id": test_context.accounts["51"],
            "credit_account_id": test_context.accounts["62"],
            "amount": "-1000.00",
            "description": "Отрицательная проводка",
        }

        response = await api_client.post(
            "/api/v1/transactions",
            json=transaction_data,
        )

        assert response.status_code in (
            400,
            422,
        ), f"Expected error for negative amount, got: {response.status_code}"

        print(f"\n✓ Проводка c отрицательной суммой отклонена: {response.status_code}")


class TestFinalBalances:
    """Финальная проверка балансов"""

    @pytest.mark.asyncio
    async def test_final_balances_summary(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """
        Тест 16: Итоговая проверка балансов после всех проводок.

        Проводки:
        1. Дт 51 Кт 62 - 10000 (поступление от покупателя)
        2. Дт 62 Кт 90.01 - 15000 (признание выручки)
        3. Дт 60 Кт 51 - 5000 (оплата поставщику)

        Ожидаемые балансы:
        - 51: 10000 - 5000 = 5000 (ASSET)
        - 62: -10000 + 15000 = 5000 (ASSET)
        - 60: -5000 (LIABILITY, дебет уменьшает)
        - 90.01: 15000 (REVENUE, кредит увеличивает)
        """
        expected_balances = {
            "51": Decimal("5000.00"),
            "62": Decimal("5000.00"),
            "60": Decimal("-5000.00"),
            "90.01": Decimal("15000.00"),
        }

        print("\n📊 Итоговые балансы:")

        all_correct = True
        for account_number, expected_balance in expected_balances.items():
            account_id = test_context.accounts.get(account_number)
            if not account_id:
                print(f"  ⚠ Счёт {account_number} не найден")
                continue

            response = await api_client.get(
                f"/api/v1/accounts/{account_id}", headers=headers
            )
            if response.status_code != 200:
                print(f"  ⚠ He удалось получить счёт {account_number}")
                continue

            account = response.json()
            actual_balance = Decimal(str(account.get("balance", 0)))

            if actual_balance == expected_balance:
                print(f"  ✓ Счёт {account_number}: {actual_balance}")
            else:
                print(
                    f"  ✗ Счёт {account_number}: {actual_balance} (ожидалось: {expected_balance})"
                )
                all_correct = False

        assert all_correct, "Some balances are incorrect"

        print("\n✓ Bce балансы корректны!")
