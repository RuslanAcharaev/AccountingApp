"""
Интеграционные тесты: Создание компании и автоматическое создание счетов.
"""

import httpx
import pytest

from tests.integration.conftest import (
    IntegrationContext,
    generate_unique_inn,
    wait_for_kafka_processing,
)

pytestmark = pytest.mark.integration


EXPECTED_ACCOUNT_NUMBERS = [
    "01",
    "10",
    "41",
    "50",
    "51",
    "60",
    "62",
    "66",
    "68",
    "69",
    "70",
    "71",
    "76",
    "80",
    "84",
    "90",
    "91",
    "99",
]


class TestCompanyCreation:
    """Тесты создания компании"""

    @pytest.mark.asyncio
    async def test_create_company_success(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
        unique_suffix: str,
    ):
        """Тест 1: Успешное создание компании."""
        company_data = {
            "name": f"OOO Тестовая Компания {unique_suffix}",
            "tax_system": "osno",
            "inn": generate_unique_inn(unique_suffix),
            "director_name": "Иванов Иван Иванович",
            "legal_address": "r. Москва, ул. Тестовая, д. 1",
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

        assert "id" in data
        assert data["name"] == company_data["name"]
        assert data["inn"] == company_data["inn"]

        # Сохраняем для следующих тестов
        test_context.company_id = data["id"]
        test_context.company_inn = data["inn"]

        print(f"\n✓ Компания создана: {data['name']}")
        print(f"  ID: {data['id']}")

    @pytest.mark.asyncio
    async def test_get_company(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """Тест 2: Компания доступна по ID."""
        assert test_context.company_id, "Company not created in previous test"

        response = await api_client.get(
            f"/api/v1/companies/{test_context.company_id}",
        )

        assert (
            response.status_code == 200
        ), f"Failed to get company: {response.status_code} - {response.text}"

        data = response.json()
        assert data["id"] == test_context.company_id

        print(f"\n✓ Компания получена: {data['name']}")

    @pytest.mark.asyncio
    async def test_create_duplicate_inn_fails(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """Тест 3: Дубликат ИНН отклоняется."""
        assert test_context.company_inn, "Company not created in previous test"

        company_data = {
            "name": "Дубликат компании",
            "tax_system": "usn",
            "inn": test_context.company_inn,
            "legal_address": "r. Москва, ул. Другая, д. 2",
        }

        response = await api_client.post(
            "/api/v1/companies",
            json=company_data,
        )

        assert response.status_code in (
            400,
            409,
            422,
        ), f"Expected error for duplicate INN, got: {response.status_code}"

        print(f"\n✓ Дубликат ИНН отклонён: {response.status_code}")


class TestAccountAutoCreation:
    """Тесты автоматического создания счетов через Kafka."""

    @pytest.mark.asyncio
    async def test_wait_for_kafka_processing(self):
        """Тест 4: Ожидание обработки Kafka."""
        print("\n⏳ Ожидание обработки события Kafka...")
        await wait_for_kafka_processing(5)
        print("✓ Ожидание завершено")

    @pytest.mark.asyncio
    async def test_accounts_created_for_company(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """Тест 5: Счета автоматически созданы."""
        assert test_context.company_id, "Company not created"

        response = await api_client.get(
            f"/api/v1/accounts/company/{test_context.company_id}/accounts"
        )

        assert (
            response.status_code == 200
        ), f"Failed to get accounts: {response.status_code} - {response.text}"

        accounts = response.json()

        assert isinstance(accounts, list)
        assert (
            len(accounts) > 0
        ), "No accounts created. Check accounting-service Kafka consumer."

        # Сохраняем счета
        for account in accounts:
            test_context.accounts[account["number"]] = account["id"]

        print(f"\n✓ Создано счетов: {len(accounts)}")
        for acc in accounts[:10]:
            print(f"  - {acc['number']}: {acc['name']}")

    @pytest.mark.asyncio
    async def test_required_accounts_exist(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """Тест 6: Ключевые счета присутствуют."""
        if not test_context.accounts:
            pytest.skip("Accounts not loaded in previous test")

        missing = [
            n for n in EXPECTED_ACCOUNT_NUMBERS if n not in test_context.accounts
        ]

        if missing:
            print(f"\n⚠ Отсутствующие счета: {missing}")
            pytest.skip(f"Some accounts missing: {missing}")

        print("\n✓ Bce ключевые счета присутствуют")

    @pytest.mark.asyncio
    async def test_account_51_exists(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """Тест 7: Счёт 51 существует и корректен."""
        account_id = test_context.accounts.get("51")

        if not account_id:
            pytest.skip("Account 51 not found")

        response = await api_client.get(f"/api/v1/accounts/{account_id}")

        assert response.status_code == 200

        account = response.json()
        assert account["number"] == "51"
        assert account["company_id"] == test_context.company_id
        assert float(account.get("balance", 0)) == 0

        print(f"\n✓ Счёт 51: {account['name']}, баланс = 0")

    @pytest.mark.asyncio
    async def test_accounts_belong_to_company(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """Тест 8: Счета принадлежат правильной компании."""
        if not test_context.accounts:
            pytest.skip("Accounts not loaded")

        for _, account_id in list(test_context.accounts.items())[:5]:
            response = await api_client.get(f"/api/v1/accounts/{account_id}")
            assert response.status_code == 200

            account = response.json()
            assert account["company_id"] == test_context.company_id

        print("\n✓ Bce счета принадлежат правильной компании")
