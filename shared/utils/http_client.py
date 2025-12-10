"""Базовый HTTP клиент для межсервисного общения"""

import time
from typing import Any

import httpx

from shared.utils.exceptions import AccountingAppException
from shared.utils.logger import get_logger

logger = get_logger(__name__)


class ServiceUnavailableException(AccountingAppException):
    """Исключение при недоступности сервиса"""

    def __init__(self, service_name: str, message: str = "Service is unavailable"):
        super().__init__(message, status_code=503)
        self.service_name = service_name


class HTTPClient:
    """Базовый HTTP клиент c retry логикой (синхронный)"""

    def __init__(
        self,
        base_url: str,
        timeout: float = 5.0,
        max_retries: int = 3,
        retry_delay: float = 1.0,
    ):
        """
        Инициализация HTTP клиента.

        Args:
            base_url: Базовый URL сервиса
            timeout: Таймаут запроса в секундах
            max_retries: Максимальное количество попыток
            retry_delay: Задержка между попытками в секундах
        """
        self.base_url = base_url
        self.timeout = timeout
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self._client: httpx.Client | None = None

        # Circuit breaker
        self._failure_count = 0
        self._circuit_open_until = 0
        self._failure_threshold = 5
        self._circuit_reset_timeout = 30.0

    def _get_client(self) -> httpx.Client:
        """Получить или создать HTTP клиент"""
        if self._client is None:
            self._client = httpx.Client(
                base_url=self.base_url,
                timeout=self.timeout,
                follow_redirects=True,
            )
        return self._client

    def _check_circuit(self) -> None:
        """Проверка состояния circuit breaker"""
        if self._failure_count >= self._failure_threshold:
            if time.time() < self._circuit_open_until:
                raise ServiceUnavailableException(
                    service_name=self.base_url, message="Circuit breaker is open"
                )
            # Пробуем восстановить
            self._failure_count = 0

    def _record_success(self) -> None:
        """Записать успешный запрос"""
        self._failure_count = 0

    def _record_failure(self) -> None:
        """Записать неудачный запрос"""
        self._failure_count += 1
        if self._failure_count >= self._failure_threshold:
            self._circuit_open_until = time.time() + self._circuit_timeout
            logger.warning(f"Circuit breaker opened for {self.base_url}")

    def _request_with_retry(
        self,
        method: str,
        url: str,
        **kwargs: Any,
    ) -> httpx.Response:
        """
        Выполнить HTTP запрос c retry логикой.

        Args:
            method: HTTP метод (GET, POST, etc.)
            url: URL запроса
            **kwargs: Дополнительные параметры для httpx

        Returns:
            Ответ от сервера

        Raises:
            ServiceUnavailableException: Если сервис недоступен после всех попыток
        """
        self._check_circuit()

        client = self._get_client()
        last_exception = None

        for attempt in range(1, self.max_retries + 1):
            try:
                response = client.request(method, url, **kwargs)
                # Если успешный ответ или клиентская ошибка (4xx), не повторяем
                if response.status_code < 500:
                    self._record_success()
                    return response
                # Серверная ошибка (5xx) - повторяем
                logger.warning(
                    f"Server error {response.status_code} on {method} {url}, attempt {attempt}/{self.max_retries}"
                )
                last_exception = Exception(f"Server error: {response.status_code}")

            except (httpx.TimeoutException, httpx.ConnectError) as e:
                logger.warning(
                    f"{type(e).__name__} on {method} {url}, attempt {attempt}/{self.max_retries}: {e}"
                )
                last_exception = e

            except Exception as e:
                logger.error(
                    f"Unexpected error on {method} {url}, attempt {attempt}/{self.max_retries}: {e}"
                )
                last_exception = e
                break

            # Ждем перед следующей попыткой (кроме последней)
            if attempt < self.max_retries:
                time.sleep(self.retry_delay * attempt)  # Exponential backoff

        # Bce попытки исчерпаны
        self._record_failure()
        raise ServiceUnavailableException(
            service_name=self.base_url,
            message=f"Service unavailable after {self.max_retries} attempts: {last_exception}",
        )

    def get(self, url: str, **kwargs: Any) -> httpx.Response:
        """GET запрос"""
        return self._request_with_retry("GET", url, **kwargs)

    def post(self, url: str, **kwargs: Any) -> httpx.Response:
        """POST запрос"""
        return self._request_with_retry("POST", url, **kwargs)

    def put(self, url: str, **kwargs: Any) -> httpx.Response:
        """PUT запрос"""
        return self._request_with_retry("PUT", url, **kwargs)

    def patch(self, url: str, **kwargs: Any) -> httpx.Response:
        """PATCH запрос"""
        return self._request_with_retry("PATCH", url, **kwargs)

    def delete(self, url: str, **kwargs: Any) -> httpx.Response:
        """DELETE запрос"""
        return self._request_with_retry("DELETE", url, **kwargs)

    def close(self) -> None:
        """Закрыть HTTP клиент"""
        if self._client:
            self._client.close()
            self._client = None

    def __enter__(self) -> "HTTPClient":
        return self

    def __exit__(self, *args) -> None:
        self.close()
