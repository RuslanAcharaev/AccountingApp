"""HTTP клиент для сервиса отчётов"""

from typing import Any
from uuid import UUID

from shared.utils.http_client import HTTPClient
from shared.utils.logger import get_logger

logger = get_logger(__name__)


class ReportsClient:
    """Клиент для работы c сервисом отчётов"""

    def __init__(
        self,
        base_url: str = "http://reports-service:8000",
        timeout: float = 10.0,
    ):
        self._client = HTTPClient(
            base_url=base_url,
            timeout=timeout,
            max_retries=3,
        )

    def get_report(self, report_id: UUID) -> dict[str, Any] | None:
        """Получить метаданные отчёта"""
        try:
            response = self._client.get(f"/api/v1/reports/{report_id}")
            if response.status_code == 200:
                return response.json()

            logger.warning(f"Report {report_id} not found: {response.status_code}")
            return None

        except Exception as e:
            logger.error(f"Error getting report {report_id}: {e}")
            return None

    def get_report_data(self, report_id: UUID) -> dict[str, Any] | None:
        """Получить данные отчёта (включая result_data)"""
        try:
            response = self._client.get(f"/api/v1/reports/{report_id}/data")
            if response.status_code == 200:
                return response.json()

            logger.warning(f"Report data {report_id} not found: {response.status_code}")
            return None

        except Exception as e:
            logger.error(f"Error getting report data {report_id}: {e}")
            return None

    def update_report_status(
        self,
        report_id: UUID,
        status: str,
        submission_id: str | None = None,
    ) -> dict[str, Any] | None:
        """Обновить статус отчёта (если есть такой эндпоинт)"""
        try:
            response = self._client.patch(
                f"/api/v1/reports/{report_id}/status",
                params={"status": status},
                json={"submission_id": submission_id} if submission_id else None,
            )
            if response.status_code == 200:
                return response.json()
            return None
        except Exception as e:
            logger.error(f"Error updating report status: {e}")
            return None

    def close(self) -> None:
        """Закрыть клиент"""
        self._client.close()


# Глобальный экземпляр
_client_instance: ReportsClient | None = None


def get_reports_client() -> ReportsClient:
    """Получить глобальный экземпляр клиента"""
    global _client_instance
    if _client_instance is None:
        _client_instance = ReportsClient()
    return _client_instance
