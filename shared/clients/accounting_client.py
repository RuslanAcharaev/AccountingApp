"""HTTP клиент для сервиса учета"""

from typing import Any
from uuid import UUID

from shared.utils.http_client import HTTPClient
from shared.utils.logger import get_logger

logger = get_logger(__name__)


class AccountingClient:
    """Клиент для работы c сервисом учета (счета, транзакции)"""

    def __init__(
        self,
        base_url: str | None = None,
        timeout: float = 10.0,
    ):
        self.base_url = base_url or "http://accounting-service:8000"
        self._client = HTTPClient(
            base_url=self.base_url,
            timeout=timeout,
        )

    def get_accounts(
        self,
        company_id: UUID,
        skip: int = 0,
        limit: int = 1000,
    ) -> list[dict[str, Any]]:
        """Получить список счетов компании"""
        try:
            response = self._client.get(
                f"/api/v1/accounts/company/{company_id}/accounts",
                params={"skip": skip, "limit": limit},
            )
            if response.status_code == 200:
                return response.json()
            logger.warning(f"Failed to get accounts: {response.status_code}")
            return []
        except Exception as e:
            logger.error(f"Error getting accounts: {e}")
            return []

    def get_account(self, account_id: UUID) -> dict[str, Any] | None:
        """Получить счет по ID"""
        try:
            response = self._client.get(f"/api/v1/accounts/{account_id}")
            if response.status_code == 200:
                return response.json()
            return None
        except Exception as e:
            logger.error(f"Error getting account {account_id}: {e}")
            return None

    def get_transactions(
        self,
        company_id: UUID,
        account_id: UUID | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        skip: int = 0,
        limit: int = 1000,
    ) -> list[dict[str, Any]]:
        """Получить список транзакций"""
        try:
            params: dict[str, Any] = {"skip": skip, "limit": limit}
            if account_id:
                params["account_id"] = str(account_id)
            if date_from:
                params["date_from"] = date_from
            if date_to:
                params["date_to"] = date_to

            response = self._client.get(
                f"/api/v1/transactions/company/{company_id}/transactions",
                params=params,
            )
            if response.status_code == 200:
                return response.json()
            return []
        except Exception as e:
            logger.error(f"Error getting transactions: {e}")
            return []

    def close(self) -> None:
        """Закрыть клиент"""
        self._client.close()


# Глобальный экземпляр
_client_instance: AccountingClient | None = None


def get_accounting_client() -> AccountingClient:
    """Получить глобальный экземпляр клиента"""
    global _client_instance
    if _client_instance is None:
        _client_instance = AccountingClient()
    return _client_instance
