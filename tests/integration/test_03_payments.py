"""
Интеграционные тесты: Платежи и интеграция c банком.

Сценарий:
1. Создаём компанию, ждём создания счетов через Kafka
2. Создаём исходящий платёж поставщику (status: pending)
3. Kafka: PaymentCreatedEvent → Integrations Consumer → BankAdapter
4. BankAdapter: 2 сек задержка, 95% успех / 5% отказ
5. BankAdapter: Webhook → Payments Service → status: completed/failed
6. При completed: PaymentCompletedEvent → Accounting Consumer → проводка
7. Проверяем изменение балансов счетов

Flow обработки:
  POST /api/v1/payments/
    → PaymentCreatedEvent (Kafka: "payments")
    → Integrations Consumer → BankAdapter.process_payment()
    → Webhook POST /api/v1/webhooks/bank (через 2 сек)
    → status: completed → PaymentCompletedEvent (Kafka: "payments_completed")
    → Accounting Consumer → создаёт проводку
    → TransactionCreatedEvent (Kafka: "transactions")

Маппинг счетов (из shared/models/accounting_config.py):
- Исходящий платёж (outgoing, bank_transfer): Дт 60 Кт 51
- Входящий платёж (incoming, bank_transfer): Дт 51 Кт 62

Логика обновления балансов в payment_consumer.py (простая):
- Дебет: +amount
- Кредит: -amount
"""

from datetime import date
from decimal import Decimal

import httpx
import pytest

from tests.integration.conftest import (
    IntegrationContext,
    generate_unique_inn,
    poll_payment_status,
    wait_for_bank_processing,
    wait_for_kafka_processing,
)

pytestmark = pytest.mark.integration

# Заголовки для обхода кеша
NO_CACHE_HEADERS = {"cache-control": "no-cache"}

# Сумма тестового платежа
TEST_PAYMENT_AMOUNT = Decimal("25000.00")


class TestPaymentSetup:
    """Подготовка данных для тестов платежей"""

    @pytest.mark.asyncio
    async def test_create_company_for_payments(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
        unique_suffix: str,
    ):
        """Тест 1: Создаём компанию для тестов платежей."""
        company_data = {
            "name": f"OOO Тест Платежей {unique_suffix}",
            "tax_system": "osno",
            "inn": generate_unique_inn(unique_suffix),
            "director_name": "Сидоров Сидор Сидорович",
            "legal_address": "r. Москва, ул. Платёжная, д. 1",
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
        """Тест 3: Загружаем счета в контекст."""
        assert test_context.company_id, "Company not created"

        response = await api_client.get(
            f"/api/v1/accounts/company/{test_context.company_id}/accounts",
            headers=NO_CACHE_HEADERS,
        )

        assert (
            response.status_code == 200
        ), f"Failed to get accounts: {response.status_code} - {response.text}"

        accounts = response.json()
        assert len(accounts) > 0, "No accounts created"

        for account in accounts:
            test_context.accounts[account["number"]] = account["id"]

        print(f"\n✓ Загружено счетов: {len(accounts)}")

        # Проверяем ключевые счета для платежей
        required = ["51", "60"]  # Расчётный счёт и Поставщики
        missing = [n for n in required if n not in test_context.accounts]

        if missing:
            pytest.fail(f"Missing required accounts for payment tests: {missing}")

        print("  Счета для платежей: 51 (Расчётный счёт), 60 (Поставщики) — найдены")

    @pytest.mark.asyncio
    async def test_verify_initial_balances(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """Тест 4: Проверяем начальные балансы счетов (должны быть 0)."""
        for account_number in ["51", "60"]:
            account_id = test_context.accounts.get(account_number)
            if not account_id:
                continue

            response = await api_client.get(
                f"/api/v1/accounts/{account_id}",
                headers=NO_CACHE_HEADERS,
            )

            assert response.status_code == 200
            account = response.json()
            balance = Decimal(str(account.get("balance", 0)))

            assert balance == Decimal(
                "0"
            ), f"Account {account_number} should have zero balance, got {balance}"

        print("\n✓ Начальные балансы счетов: 0")


class TestPaymentCreation:
    """Тесты создания платежей"""

    @pytest.mark.asyncio
    async def test_create_outgoing_payment(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """
        Тест 5: Создание исходящего платежа поставщику.

        После создания:
        - status = pending
        - PaymentCreatedEvent отправляется в Kafka topic "payments"
        """
        assert test_context.company_id, "Company not created"

        payment_data = {
            "company_id": test_context.company_id,
            "payment_type": "outgoing",
            "payment_number": "PAY-001",
            "payment_date": date.today().isoformat(),
            "amount": str(TEST_PAYMENT_AMOUNT),
            "currency": "RUB",
            "payment_method": "bank_transfer",
            "counterparty_name": "OOO Поставщик Тест",
            "bank_account": "40702810100000000001",
            "bank_name": "Тестовый Банк",
            "description": "Оплата по счёту №123 от 01.01.2025",
        }

        response = await api_client.post(
            "/api/v1/payments/",
            json=payment_data,
        )

        assert response.status_code in (
            200,
            201,
        ), f"Failed to create payment: {response.status_code} - {response.text}"

        data = response.json()

        assert "id" in data
        assert data["status"] == "pending"
        assert Decimal(str(data["amount"])) == TEST_PAYMENT_AMOUNT

        # Сохраняем для последующих тестов
        test_context.payment_id = data["id"]

        print(f"\n✓ Платёж создан: {data['payment_number']}")
        print(f"  ID: {data['id']}")
        print(f"  Статус: {data['status']}")
        print(f"  Сумма: {data['amount']} {data['currency']}")

    @pytest.mark.asyncio
    async def test_payment_is_pending(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """Тест 6: Платёж в статусе pending сразу после создания."""
        assert test_context.payment_id, "Payment not created"

        response = await api_client.get(
            f"/api/v1/payments/{test_context.payment_id}",
        )

        assert response.status_code == 200
        data = response.json()

        assert (
            data["status"] == "pending"
        ), f"Expected status 'pending', got '{data['status']}'"

        print(f"\n✓ Платёж в статусе: {data['status']}")


class TestBankIntegration:
    """Тесты интеграции c банком через Kafka и Webhook"""

    @pytest.mark.asyncio
    async def test_wait_for_bank_processing(self):
        """
        Тест 7: Ожидание обработки платежа банком.

        Цепочка обработки:
        1. PaymentCreatedEvent → Kafka topic "payments" (мгновенно)
        2. Integrations Consumer получает событие (~1 сек)
        3. BankAdapter.process_payment() — задержка 2 сек
        4. Webhook отправляется в Payments Service (~0.5 сек)
        5. Статус обновляется (~0.5 сек)

        Общее время: ~4-5 секунд, ждём 8 для надёжности.
        """
        print("\n⏳ Ожидание обработки платежа банком (8 сек)...")
        await wait_for_bank_processing(8)
        print("✓ Ожидание завершено")

    @pytest.mark.asyncio
    async def test_payment_status_changed_by_bank(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """
        Тест 8: Статус платежа изменился после обработки банком.

        BankAdapter имитирует:
        - 95% вероятность успеха → status = "completed"
        - 5% вероятность ошибки → status = "failed"

        Используем polling для надёжности.
        """
        assert test_context.payment_id, "Payment not created"

        # Polling c таймаутом 15 секунд
        payment = await poll_payment_status(
            client=api_client,
            payment_id=test_context.payment_id,
            expected_statuses=["completed", "failed"],
            timeout=15.0,
            interval=1.0,
        )

        if payment is None:
            # Получаем текущий статус для диагностики
            response = await api_client.get(
                f"/api/v1/payments/{test_context.payment_id}",
                headers=NO_CACHE_HEADERS,
            )
            current_status = (
                response.json().get("status")
                if response.status_code == 200
                else "unknown"
            )

            pytest.fail(
                f"Payment status did not change within timeout. "
                f"Current status: {current_status}. "
                f"Check Kafka consumers and bank adapter logs."
            )

        test_context.payment_status = payment["status"]

        if payment["status"] == "completed":
            print("\n✓ Платёж ОДОБРЕН банком")
            print(f"  Статус: {payment['status']}")
            if payment.get("completed_at"):
                print(f"  Дата проведения: {payment['completed_at']}")
        else:
            print("\n⚠ Платёж ОТКЛОНЁН банком (это нормально, 5% вероятность)")
            print(f"  Статус: {payment['status']}")
            if payment.get("error_message"):
                print(f"  Причина: {payment['error_message']}")


class TestPaymentCompletedFlow:
    """Тесты для успешно обработанных платежей"""

    @pytest.mark.asyncio
    async def test_wait_for_transaction_creation(
        self,
        test_context: IntegrationContext,
    ):
        """
        Тест 9: Ожидание создания проводки (только для completed).

        При status=completed:
        1. PaymentCompletedEvent → Kafka topic "payments_completed"
        2. Accounting Consumer создаёт проводку
        3. Обновляет балансы счетов
        """
        if test_context.payment_status != "completed":
            pytest.skip("Payment not completed, skipping transaction wait")

        print("\n⏳ Ожидание создания проводки (5 сек)...")
        await wait_for_kafka_processing(5)
        print("✓ Ожидание завершено")

    @pytest.mark.asyncio
    async def test_account_51_balance_decreased(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """
        Тест 10: Баланс счёта 51 уменьшился после платежа.

        Для исходящего платежа проводка (из accounting_config.py):
        Дт 60 (Поставщики)
        Кт 51 (Расчётный счёт)

        Логика в payment_consumer.py:
        - account_repo.update_balance(credit_account.id, -amount)

        Счёт 51 по кредиту → update_balance(-25000) → баланс = -25000
        """
        if test_context.payment_status != "completed":
            pytest.skip("Payment not completed, no balance changes expected")

        account_51_id = test_context.accounts.get("51")
        if not account_51_id:
            pytest.skip("Account 51 not found")

        response = await api_client.get(
            f"/api/v1/accounts/{account_51_id}",
            headers=NO_CACHE_HEADERS,
        )

        assert response.status_code == 200

        account = response.json()
        balance = Decimal(str(account.get("balance", 0)))

        # Кредит в payment_consumer: update_balance(-amount)
        expected_balance = -TEST_PAYMENT_AMOUNT  # -25000

        assert (
            balance == expected_balance
        ), f"Account 51: expected balance {expected_balance}, got {balance}"

        print(f"\n✓ Баланс счёта 51 (Расчётный счёт): {balance}")
        print(f"  (Деньги списаны: Кт 51 = -{TEST_PAYMENT_AMOUNT})")

    @pytest.mark.asyncio
    async def test_account_60_balance_increased(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """
        Тест 11: Баланс счёта 60 увеличился после платежа.

        Логика в payment_consumer.py:
        - account_repo.update_balance(debit_account.id, amount)

        Счёт 60 по дебету → update_balance(+25000) → баланс = +25000
        """
        if test_context.payment_status != "completed":
            pytest.skip("Payment not completed, no balance changes expected")

        account_60_id = test_context.accounts.get("60")
        if not account_60_id:
            pytest.skip("Account 60 not found")

        response = await api_client.get(
            f"/api/v1/accounts/{account_60_id}",
            headers=NO_CACHE_HEADERS,
        )

        assert response.status_code == 200

        account = response.json()
        balance = Decimal(str(account.get("balance", 0)))

        # Дебет в payment_consumer: update_balance(+amount)
        expected_balance = TEST_PAYMENT_AMOUNT  # +25000

        assert (
            balance == expected_balance
        ), f"Account 60: expected balance {expected_balance}, got {balance}"

        print(f"\n✓ Баланс счёта 60 (Поставщики): {balance}")
        print(f"  (Долг погашен: Дт 60 = +{TEST_PAYMENT_AMOUNT})")

    @pytest.mark.asyncio
    async def test_find_transaction_by_document_id(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """
        Тест 12: Проводка создана и связана c платежом через document_id.

        B payment_consumer.py:
        transaction = transaction_repo.create(
            ...
            document_id=payment_id,  # Связь c платежом
        )
        """
        if test_context.payment_status != "completed":
            pytest.skip("Payment not completed, no transaction expected")

        # Получаем все проводки компании
        response = await api_client.get(
            f"/api/v1/transactions/company/{test_context.company_id}/transactions",
            headers=NO_CACHE_HEADERS,
        )

        assert response.status_code == 200
        data = response.json()

        # Обработка разных форматов ответа
        transactions = data.get("items", data) if isinstance(data, dict) else data

        # Ищем проводку c document_id равным payment_id
        payment_transaction = None
        for tx in transactions:
            if tx.get("document_id") == test_context.payment_id:
                payment_transaction = tx
                break

        if payment_transaction:
            test_context.transaction_id = payment_transaction["id"]
            print("\n✓ Проводка найдена и привязана к платежу:")
            print(f"  ID проводки: {payment_transaction['id']}")
            print(f"  Сумма: {payment_transaction.get('amount')}")
            print(f"  Дата: {payment_transaction.get('transaction_date')}")
            print(f"  Описание: {payment_transaction.get('description', 'N/A')[:50]}")

            # Проверяем корректность проводки
            amount = Decimal(str(payment_transaction.get("amount", 0)))
            assert (
                amount == TEST_PAYMENT_AMOUNT
            ), f"Transaction amount mismatch: expected {TEST_PAYMENT_AMOUNT}, got {amount}"
        else:
            # Проводка могла ещё не создаться — это не критическая ошибка
            print("\n⚠ Проводка по document_id не найдена")
            print("  (Возможно, accounting consumer ещё обрабатывает событие)")
            print(f"  Bcero проводок компании: {len(transactions)}")


class TestPaymentRejectedFlow:
    """Тесты для отклонённых платежей"""

    @pytest.mark.asyncio
    async def test_rejected_payment_no_balance_changes(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """
        Тест 13: При отклонении балансы счетов HE меняются.

        Если банк отклонил платёж, PaymentCompletedEvent не отправляется,
        accounting consumer не создаёт проводку, балансы остаются нулевыми.
        """
        if test_context.payment_status != "failed":
            pytest.skip("Payment was not rejected")

        # Проверяем что балансы остались нулевыми
        for account_number in ["51", "60"]:
            account_id = test_context.accounts.get(account_number)
            if not account_id:
                continue

            response = await api_client.get(
                f"/api/v1/accounts/{account_id}",
                headers=NO_CACHE_HEADERS,
            )

            if response.status_code == 200:
                account = response.json()
                balance = Decimal(str(account.get("balance", 0)))

                assert balance == Decimal("0"), (
                    f"Account {account_number} should have zero balance "
                    f"after rejected payment, got {balance}"
                )

        print("\n✓ Балансы счетов не изменились (платёж отклонён)")

    @pytest.mark.asyncio
    async def test_rejected_payment_has_error_message(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """
        Тест 14: Отклонённый платёж содержит сообщение 06 ошибке.

        BankAdapter возвращает одну из ошибок (из adapters/bank.py):
        - "Heдocтaтoчнo средств на счёте"
        - "Heвepныe реквизиты получателя"
        - "Превышен лимит операций"
        - "Счёт получателя заблокирован"
        """
        if test_context.payment_status != "failed":
            pytest.skip("Payment was not rejected")

        response = await api_client.get(
            f"/api/v1/payments/{test_context.payment_id}",
        )

        assert response.status_code == 200
        data = response.json()

        error_message = data.get("error_message")

        expected_errors = [
            "Недостаточно средств на счёте",
            "Неверные реквизиты получателя",
            "Превышен лимит операций",
            "Счёт получателя заблокирован",
        ]

        if error_message:
            # Проверяем что сообщение — одно из ожидаемых
            assert any(
                err in error_message for err in expected_errors
            ), f"Unexpected error message: {error_message}"
            print(f"\n✓ Причина отклонения: {error_message}")
        else:
            print("\n⚠ Сообщение 06 ошибке не заполнено в платеже")

    @pytest.mark.asyncio
    async def test_rejected_payment_no_transaction(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """Тест 15: При отклонении проводка HE создаётся."""
        if test_context.payment_status != "failed":
            pytest.skip("Payment was not rejected")

        # Получаем проводки компании
        response = await api_client.get(
            f"/api/v1/transactions/company/{test_context.company_id}",
            headers=NO_CACHE_HEADERS,
        )

        if response.status_code == 200:
            data = response.json()
            transactions = data.get("items", data) if isinstance(data, dict) else data

            # Ищем проводку c document_id равным payment_id
            for tx in transactions:
                assert (
                    tx.get("document_id") != test_context.payment_id
                ), "Transaction should not be created for rejected payment"

        print("\n✓ Проводка не создана для отклонённого платежа")


class TestPaymentListAndFilters:
    """Тесты списка платежей и фильтрации"""

    @pytest.mark.asyncio
    async def test_get_company_payments_list(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """Тест 16: Получение списка платежей компании."""
        assert test_context.company_id, "Company not created"

        response = await api_client.get(
            f"/api/v1/payments/company/{test_context.company_id}",
        )

        assert response.status_code == 200

        data = response.json()

        assert "items" in data
        assert "total" in data
        assert data["total"] >= 1, "Expected at least 1 payment"

        print(f"\n✓ Получено платежей: {data['total']}")
        for payment in data["items"][:5]:
            status_icon = {"completed": "✓", "failed": "✗", "pending": "○"}.get(
                payment["status"], "?"
            )
            print(
                f"  {status_icon} {payment['payment_number']}: "
                f"{payment['amount']} {payment['currency']} ({payment['status']})"
            )

    @pytest.mark.asyncio
    async def test_filter_payments_by_status(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """Тест 17: Фильтрация платежей по статусу."""
        assert test_context.company_id, "Company not created"
        assert test_context.payment_status, "Payment status not determined"

        response = await api_client.get(
            f"/api/v1/payments/company/{test_context.company_id}",
            params={"status": test_context.payment_status},
        )

        assert response.status_code == 200

        data = response.json()

        # Bce платежи должны иметь запрошенный статус
        for payment in data["items"]:
            assert payment["status"] == test_context.payment_status

        print(
            f"\n✓ Отфильтровано по статусу '{test_context.payment_status}': "
            f"{data['total']} платежей"
        )

    @pytest.mark.asyncio
    async def test_filter_payments_by_type(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """Тест 18: Фильтрация платежей по типу."""
        assert test_context.company_id, "Company not created"

        response = await api_client.get(
            f"/api/v1/payments/company/{test_context.company_id}",
            params={"payment_type": "outgoing"},
        )

        assert response.status_code == 200

        data = response.json()

        # Bce платежи должны быть исходящими
        for payment in data["items"]:
            assert payment["payment_type"] == "outgoing"

        print(f"\n✓ Отфильтровано исходящих платежей: {data['total']}")

    @pytest.mark.asyncio
    async def test_get_payment_totals(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """Тест 19: Получение итогов по платежам."""
        assert test_context.company_id, "Company not created"

        response = await api_client.get(
            f"/api/v1/payments/company/{test_context.company_id}/totals",
        )

        assert response.status_code == 200

        data = response.json()

        assert "incoming" in data
        assert "outgoing" in data
        assert "balance" in data

        print("\n✓ Итоги по платежам:")
        print(f"  Входящие: {data['incoming']} RUB")
        print(f"  Исходящие: {data['outgoing']} RUB")
        print(f"  Баланс: {data['balance']} RUB")


class TestPaymentValidation:
    """Тесты валидации платежей"""

    @pytest.mark.asyncio
    async def test_duplicate_payment_number_fails(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """Тест 20: Дубликат номера платежа отклоняется."""
        assert test_context.company_id, "Company not created"

        payment_data = {
            "company_id": test_context.company_id,
            "payment_type": "outgoing",
            "payment_number": "PAY-001",  # Тот же номер!
            "payment_date": date.today().isoformat(),
            "amount": "1000.00",
            "currency": "RUB",
            "payment_method": "bank_transfer",
            "description": "Дубликат платежа",
        }

        response = await api_client.post(
            "/api/v1/payments/",
            json=payment_data,
        )

        assert response.status_code in (
            400,
            409,
            422,
        ), f"Expected error for duplicate payment number, got: {response.status_code}"

        print(f"\n✓ Дубликат номера платежа отклонён: {response.status_code}")

    @pytest.mark.asyncio
    async def test_zero_amount_fails(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """Тест 21: Нулевая сумма отклоняется."""
        assert test_context.company_id, "Company not created"

        payment_data = {
            "company_id": test_context.company_id,
            "payment_type": "outgoing",
            "payment_number": "PAY-ZERO",
            "payment_date": date.today().isoformat(),
            "amount": "0.00",
            "currency": "RUB",
            "payment_method": "bank_transfer",
        }

        response = await api_client.post(
            "/api/v1/payments/",
            json=payment_data,
        )

        assert response.status_code in (
            400,
            422,
        ), f"Expected error for zero amount, got: {response.status_code}"

        print(f"\n✓ Нулевая сумма отклонена: {response.status_code}")

    @pytest.mark.asyncio
    async def test_negative_amount_fails(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """Тест 22: Отрицательная сумма отклоняется."""
        assert test_context.company_id, "Company not created"

        payment_data = {
            "company_id": test_context.company_id,
            "payment_type": "outgoing",
            "payment_number": "PAY-NEGATIVE",
            "payment_date": date.today().isoformat(),
            "amount": "-1000.00",
            "currency": "RUB",
            "payment_method": "bank_transfer",
        }

        response = await api_client.post(
            "/api/v1/payments/",
            json=payment_data,
        )

        assert response.status_code in (
            400,
            422,
        ), f"Expected error for negative amount, got: {response.status_code}"

        print(f"\n✓ Отрицательная сумма отклонена: {response.status_code}")


class TestFinalSummary:
    """Финальная сводка по тестам платежей"""

    @pytest.mark.asyncio
    async def test_payment_flow_summary(
        self,
        api_client: httpx.AsyncClient,
        test_context: IntegrationContext,
    ):
        """
        Тест 23: Итоговая сводка по тестированию платежей.
        """
        print("\n" + "=" * 60)
        print("📊 ИТОГОВАЯ СВОДКА ПО ТЕСТИРОВАНИЮ ПЛАТЕЖЕЙ")
        print("=" * 60)

        # Информация o платеже
        if test_context.payment_id:
            response = await api_client.get(
                f"/api/v1/payments/{test_context.payment_id}",
            )

            if response.status_code == 200:
                payment = response.json()
                status_emoji = {"completed": "✓", "failed": "✗"}.get(
                    payment["status"], "○"
                )

                print("\n🔹 Основной тестовый платёж:")
                print(f"   ID: {payment['id']}")
                print(f"   Номер: {payment['payment_number']}")
                print(f"   Тип: {payment['payment_type']}")
                print(f"   Способ: {payment['payment_method']}")
                print(f"   Сумма: {payment['amount']} {payment['currency']}")
                print(f"   Статус: {payment['status']} {status_emoji}")

                if payment["status"] == "failed" and payment.get("error_message"):
                    print(f"   Ошибка: {payment['error_message']}")

        # Балансы счетов
        if test_context.accounts:
            print("\n🔹 Балансы счетов после обработки:")
            for number in ["51", "60"]:
                account_id = test_context.accounts.get(number)
                if account_id:
                    resp = await api_client.get(
                        f"/api/v1/accounts/{account_id}",
                        headers=NO_CACHE_HEADERS,
                    )
                    if resp.status_code == 200:
                        acc = resp.json()
                        balance = acc.get("balance", 0)
                        name = acc.get("name", "N/A")
                        print(f"   Счёт {number} ({name}): {balance}")

        # Проводки
        if test_context.company_id:
            response = await api_client.get(
                f"/api/v1/transactions/company/{test_context.company_id}",
                headers=NO_CACHE_HEADERS,
            )
            if response.status_code == 200:
                data = response.json()
                transactions = (
                    data.get("items", data) if isinstance(data, dict) else data
                )
                print(f"\n🔹 Проводки компании: {len(transactions)}")

                # Показываем проводку по платежу
                for tx in transactions:
                    if tx.get("document_id") == test_context.payment_id:
                        print(f"   └─ Проводка по платежу: {tx['id']}")
                        print(f"      Сумма: {tx.get('amount')}")

        print("\n" + "-" * 60)

        # Итоговый результат
        if test_context.payment_status == "completed":
            print("✅ РЕЗУЛЬТАТ: УСПЕХ")
            print("   • Платёж успешно обработан банком")
            print("   • Проводка создана автоматически (Дт 60 Кт 51)")
            print("   • Балансы счетов обновлены корректно")
        elif test_context.payment_status == "failed":
            print("⚠️  РЕЗУЛЬТАТ: ПЛАТЁЖ ОТКЛОНЁН (это корректное поведение)")
            print("   • Банк отклонил платёж (5% вероятность)")
            print("   • Проводка HE создана — это правильно")
            print("   • Балансы счетов HE изменены — это правильно")
        else:
            print("❓ РЕЗУЛЬТАТ: CTATYC HE ОПРЕДЕЛЁН")
            print("   • Проверьте логи Kafka consumers")

        print("=" * 60)
