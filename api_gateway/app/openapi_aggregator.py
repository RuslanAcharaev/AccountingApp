"""
Агрегатор OpenAPI схем c downstream сервисов
"""

import asyncio
from typing import Any

import httpx

from shared.utils.logger import get_logger

logger = get_logger(__name__)


class OpenAPIAggregator:
    """Собирает и объединяет OpenAPI схемы co всех микросервисов"""

    def __init__(self, http_client: httpx.AsyncClient, service_urls: dict[str, str]):
        self.client = http_client
        self.service_urls = service_urls
        self._cached_schema: dict[str, Any] | None = None

    async def get_aggregated_schema(
        self, force_refresh: bool = False
    ) -> dict[str, Any]:
        """
        Получить объединённую OpenAPI схему.

        Args:
            force_refresh: Принудительно обновить кеш

        Returns:
            Объединённая OpenAPI схема
        """
        if self._cached_schema is not None and not force_refresh:
            return self._cached_schema

        # Собираем схемы co всех сервисов параллельно
        tasks = {
            name: self._fetch_schema(name, url)
            for name, url in self.service_urls.items()
        }

        results = await asyncio.gather(*tasks.values(), return_exceptions=True)
        schemas = dict(zip(tasks.keys(), results, strict=False))

        # Объединяем схемы
        aggregated = self._merge_schemas(schemas)
        self._cached_schema = aggregated

        return aggregated

    async def _fetch_schema(
        self, service_name: str, base_url: str
    ) -> dict[str, Any] | None:
        """Получить OpenAPI схему от сервиса"""
        try:
            response = await self.client.get(f"{base_url}/openapi.json", timeout=10.0)
            if response.status_code == 200:
                logger.debug(f"Fetched OpenAPI schema from {service_name}")
                return response.json()
            else:
                logger.warning(
                    f"Failed to fetch schema from {service_name}: {response.status_code}"
                )
                return None
        except Exception as e:
            logger.warning(f"Error fetching schema from {service_name}: {e}")
            return None

    def _merge_schemas(
        self, schemas: dict[str, dict[str, Any] | Exception | None]
    ) -> dict[str, Any]:
        """Объединить OpenAPI схемы в одну"""

        aggregated: dict[str, Any] = {
            "openapi": "3.1.0",
            "info": {
                "title": "AccountingApp API",
                "description": "Объединённая документация всех микросервисов",
                "version": "0.1.0",
            },
            "paths": {},
            "components": {
                "schemas": {},
                "securitySchemes": {
                    "BearerAuth": {
                        "type": "http",
                        "scheme": "bearer",
                        "bearerFormat": "JWT",
                    }
                },
            },
            "tags": [],
        }

        # Красивые имена сервисов для тегов
        service_titles = {
            "users": "👤 Users Service",
            "accounting": "📊 Accounting Service",
            "documents": "📄 Documents Service",
            "reports": "📈 Reports Service",
            "payments": "💳 Payments Service",
            "integrations": "🔗 Integrations Service",
        }

        for service_name, schema in schemas.items():
            if schema is None or isinstance(schema, Exception):
                # Добавляем заглушку для недоступного сервиса
                aggregated["tags"].append(
                    {
                        "name": service_titles.get(service_name, service_name),
                        "description": "⚠️ Сервис недоступен",
                    }
                )
                continue

            service_title = service_titles.get(service_name, service_name)

            # Добавляем тег сервиса
            aggregated["tags"].append(
                {
                    "name": service_title,
                    "description": schema.get("info", {}).get("description", ""),
                }
            )

            # Обрабатываем paths
            for path, methods in schema.get("paths", {}).items():
                if path in ("/health", "/ready", "/"):
                    continue  # Пропускаем служебные эндпоинты

                new_methods = {}
                for method, operation in methods.items():
                    if isinstance(operation, dict):
                        # Заменяем теги на тег сервиса
                        operation = operation.copy()
                        operation["tags"] = [service_title]

                        # Обновляем ссылки на схемы
                        operation = self._prefix_refs(operation, service_name)

                        new_methods[method] = operation

                # Объединяем пути (если путь уже есть, объединяем методы)
                if path in aggregated["paths"]:
                    aggregated["paths"][path].update(new_methods)
                else:
                    aggregated["paths"][path] = new_methods

            # Обрабатываем компоненты (схемы)
            for schema_name, schema_def in (
                schema.get("components", {}).get("schemas", {}).items()
            ):
                # Добавляем префикс сервиса к имени схемы
                prefixed_name = f"{service_name.capitalize()}_{schema_name}"
                prefixed_schema = self._prefix_refs(schema_def, service_name)
                aggregated["components"]["schemas"][prefixed_name] = prefixed_schema

        return aggregated

    def _prefix_refs(self, obj: Any, service_name: str) -> Any:
        """Рекурсивно добавляет префикс сервиса к $ref"""
        if isinstance(obj, dict):
            result = {}
            for key, value in obj.items():
                if key == "$ref" and isinstance(value, str):
                    # #/components/schemas/User -> #/components/schemas/Users_User
                    if value.startswith("#/components/schemas/"):
                        schema_name = value.split("/")[-1]
                        result[
                            key
                        ] = f"#/components/schemas/{service_name.capitalize()}_{schema_name}"
                    else:
                        result[key] = value
                else:
                    result[key] = self._prefix_refs(value, service_name)
            return result
        elif isinstance(obj, list):
            return [self._prefix_refs(item, service_name) for item in obj]
        else:
            return obj

    def invalidate_cache(self) -> None:
        """Сбросить кеш схемы"""
        self._cached_schema = None
