"""
Маршрутизация запросов к downstream сервисам
"""

import os
from typing import ClassVar

import httpx
from fastapi import Request, status
from fastapi.responses import JSONResponse, Response

from shared.utils.logger import get_logger

logger = get_logger(__name__)


class ServiceRouter:
    """Роутер для маршрутизации запросов к микросервисам"""

    # Маппинг префиксов путей на сервисы
    ROUTE_MAP: ClassVar[dict[str, str]] = {
        # Users service
        "/api/v1/auth": "users",
        "/api/v1/users": "users",
        "/api/v1/companies": "users",
        # Accounting service
        "/api/v1/accounts": "accounting",
        "/api/v1/transactions": "accounting",
        # Documents service
        "/api/v1/documents": "documents",
        # Reports service
        "/api/v1/reports": "reports",
        # Payments service
        "/api/v1/payments": "payments",
        # Integrations service
        "/api/v1/integrations": "integrations",
        "/api/v1/bank": "integrations",
        "/api/v1/edo": "integrations",
        "/api/v1/fns": "integrations",
        "/api/v1/sfr": "integrations",
    }

    # Базовые URL сервисов (из переменных окружения)
    SERVICE_URLS: ClassVar[dict[str, str]] = {
        "users": os.getenv("USERS_SERVICE_URL", "http://users-service:8000"),
        "accounting": os.getenv(
            "ACCOUNTING_SERVICE_URL", "http://accounting-service:8000"
        ),
        "documents": os.getenv(
            "DOCUMENTS_SERVICE_URL", "http://documents-service:8000"
        ),
        "reports": os.getenv("REPORTS_SERVICE_URL", "http://reports-service:8000"),
        "payments": os.getenv("PAYMENTS_SERVICE_URL", "http://payments-service:8000"),
        "integrations": os.getenv(
            "INTEGRATIONS_SERVICE_URL", "http://integrations-service:8000"
        ),
    }

    def __init__(self, http_client: httpx.AsyncClient):
        self.client = http_client

    def _resolve_service(self, path: str) -> tuple[str, str] | None:
        """
        Определить целевой сервис по пути запроса.

        Returns:
            Tuple (service_name, base_url) или None если сервис не найден
        """
        for prefix, service_name in self.ROUTE_MAP.items():
            if path.startswith(prefix):
                base_url = self.SERVICE_URLS.get(service_name)
                if base_url:
                    return service_name, base_url
        return None

    async def route_request(self, request: Request, path: str) -> Response:
        """
        Маршрутизировать и проксировать запрос к целевому сервису.

        Args:
            request: Входящий FastAPI запрос
            path: Полный путь запроса (например, /api/v1/users/me)

        Returns:
            Response от downstream сервиса или ошибка
        """
        # Определяем целевой сервис
        resolved = self._resolve_service(path)

        if resolved is None:
            logger.warning(f"No service found for path: {path}")
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content={"error": "Service not found", "path": path},
            )

        service_name, base_url = resolved
        target_url = f"{base_url}{path}"

        # Добавляем query параметры
        if request.query_params:
            target_url = f"{target_url}?{request.query_params}"

        logger.debug(
            f"Routing {request.method} {path} -> {service_name} ({target_url})"
        )

        try:
            # Читаем тело запроса
            body = await request.body()

            # Подготавливаем заголовки (пробрасываем важные)
            headers = self._prepare_headers(request)

            # Выполняем запрос к downstream сервису
            response = await self.client.request(
                method=request.method,
                url=target_url,
                headers=headers,
                content=body,
            )

            # Подготавливаем заголовки ответа
            response_headers = self._prepare_response_headers(response)

            logger.debug(f"Response from {service_name}: {response.status_code}")

            return Response(
                content=response.content,
                status_code=response.status_code,
                headers=response_headers,
            )

        except httpx.ConnectError:
            logger.error(f"Cannot connect to {service_name} at {base_url}")
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content={"error": "Service unavailable", "service": service_name},
            )
        except httpx.TimeoutException:
            logger.error(f"Timeout connecting to {service_name}")
            return JSONResponse(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                content={"error": "Service timeout", "service": service_name},
            )
        except Exception as e:
            logger.exception(f"Error proxying to {service_name}: {e}")
            return JSONResponse(
                status_code=status.HTTP_502_BAD_GATEWAY,
                content={"error": "Gateway error", "details": str(e)},
            )

    def _prepare_headers(self, request: Request) -> dict[str, str]:
        """Подготовить заголовки для downstream запроса"""
        # Заголовки, которые нужно пробросить
        forward_headers = [
            "content-type",
            "authorization",
            "accept",
            "accept-language",
            "x-request-id",
            "x-correlation-id",
        ]

        headers = {}
        for header in forward_headers:
            value = request.headers.get(header)
            if value:
                headers[header] = value

        # Добавляем X-Forwarded заголовки
        headers["x-forwarded-for"] = (
            request.client.host if request.client else "unknown"
        )
        headers["x-forwarded-proto"] = request.url.scheme
        headers["x-forwarded-host"] = request.headers.get("host", "")

        return headers

    def _prepare_response_headers(self, response: httpx.Response) -> dict[str, str]:
        """Подготовить заголовки ответа (убрать hop-by-hop заголовки)"""
        # Заголовки, которые не нужно пробрасывать
        skip_headers = {
            "content-length",
            "content-encoding",
            "transfer-encoding",
            "connection",
            "keep-alive",
            "proxy-authenticate",
            "proxy-authorization",
            "te",
            "trailers",
            "upgrade",
        }

        return {
            key: value
            for key, value in response.headers.items()
            if key.lower() not in skip_headers
        }
