"""HTTP клиент для сервиса платежей"""

from datetime import date
from typing import Any
from uuid import UUID

from shared.utils.http_client import HTTPClient
from shared.utils.logger import get_logger

logger = get_logger(__name__)


class PaymentsClient:
    """Клиент для работы c сервисом платежей"""

    def __init__(
        self,
        base_url: str = "http://payments-service:8000",
        timeout: float = 10.0,
    ):
        self._client = HTTPClient(base_url=base_url, timeout=timeout, max_retries=3)

    def get_payments(
        self,
        company_id: UUID,
        payment_type: str | None = None,
        status: str | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        skip: int = 0,
        limit: int = 1000,
    ) -> dict[str, Any]:
        """
        Получить платежи компании.

        Returns:
            {"items": [...], "total": N, "skip": 0, "limit": 100}
        """
        try:
            params: dict[str, Any] = {"skip": skip, "limit": limit}
            if payment_type:
                params["payment_type"] = payment_type
            if status:
                params["status"] = status
            if date_from:
                params["date_from"] = date_from.isoformat()
            if date_to:
                params["date_to"] = date_to.isoformat()

            response = self._client.get(
                f"/api/v1/payments/company/{company_id}",
                params=params,
            )
            if response.status_code == 200:
                return response.json()

            logger.warning(f"Failed to get payments: {response.status_code}")
            return {"items": [], "total": 0, "skip": skip, "limit": limit}

        except Exception as e:
            logger.error(f"Error getting payments: {e}")
            return {"items": [], "total": 0, "skip": skip, "limit": limit}

    def get_totals(
        self,
        company_id: UUID,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> dict[str, Any]:
        """
        Получить итоги по платежам.

        Returns:
            {"incoming": "...", "outgoing": "...", "balance": "..."}
        """
        try:
            params: dict[str, Any] = {}
            if date_from:
                params["date_from"] = date_from.isoformat()
            if date_to:
                params["date_to"] = date_to.isoformat()

            response = self._client.get(
                f"/api/v1/payments/company/{company_id}/totals",
                params=params,
            )
            if response.status_code == 200:
                return response.json()

            return {"incoming": "0", "outgoing": "0", "balance": "0"}

        except Exception as e:
            logger.error(f"Error getting payment totals: {e}")
            return {"incoming": "0", "outgoing": "0", "balance": "0"}

    def update_status(
        self,
        payment_id: UUID,
        status: str,
        error_message: str | None = None,
        bank_reference: str | None = None,
    ) -> dict[str, Any] | None:
        """
        Обновить статус платежа.

        Args:
            payment_id: ID платежа
            status: Новый статус (completed, failed, cancelled)
            error_message: Сообщение o6 ошибке (для failed)
            bank_reference: Референс банка (для completed)
        """
        try:
            response = self._client.patch(
                f"/api/v1/payments/{payment_id}/status",
                params={"new_status": status},
            )

            if response.status_code == 200:
                return response.json()

            logger.warning(f"Failed to update payment status: {response.status_code}")
            return None

        except Exception as e:
            logger.error(f"Error updating payment status: {e}")
            return None

    def complete_payment(self, payment_id: UUID) -> dict[str, Any] | None:
        """Провести платёж"""
        try:
            response = self._client.post(f"/api/v1/payments/{payment_id}/complete")
            if response.status_code == 200:
                return response.json()
            return None
        except Exception as e:
            logger.error(f"Error completing payment: {e}")
            return None

    def fail_payment(
        self,
        payment_id: UUID,
        error_message: str,
    ) -> dict[str, Any] | None:
        """Отклонить платёж"""
        try:
            response = self._client.patch(
                f"/api/v1/payments/{payment_id}/status",
                params={"new_status": "failed"},
            )
            if response.status_code == 200:
                return response.json()
            return None
        except Exception as e:
            logger.error(f"Error failing payment: {e}")
            return None

    def close(self) -> None:
        """Закрыть клиент"""
        self._client.close()


# Глобальный экземпляр
_client_instance: PaymentsClient | None = None


def get_payments_client() -> PaymentsClient:
    """Получить глобальный экземпляр клиента"""
    global _client_instance
    if _client_instance is None:
        _client_instance = PaymentsClient()
    return _client_instance
