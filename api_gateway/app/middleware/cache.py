"""
Кеширование ответов через Redis.
"""

import hashlib
from typing import Callable, ClassVar

from fastapi import Request, Response
from starlette.background import BackgroundTask
from starlette.middleware.base import BaseHTTPMiddleware

from shared.utils.logger import get_logger
from shared.utils.redis_client import AsyncRedisClient

logger = get_logger(__name__)


class CacheConfig:
    """Конфигурация кеширования"""

    DEFAULT_TTL = 60

    # TTL для разных типов данных
    TTL_MAP: ClassVar[dict[str, int]] = {
        "/api/v1/accounts": 30,
        "/api/v1/transactions": 15,
        "/api/v1/reports": 300,
        "/api/v1/documents": 60,
        "/api/v1/companies": 120,
        "/api/v1/users/me": 30,
    }

    # Пути, которые HE кешируем
    NO_CACHE_PATHS: ClassVar[set[str]] = {
        "/api/v1/auth",
        "/api/v1/payments",
    }

    # Системные пути (не кешируем)
    SYSTEM_PATHS: ClassVar[set[str]] = {
        "/health",
        "/ready",
        "/docs",
        "/redoc",
        "/openapi.json",
        "/",
    }

    MAX_CACHE_SIZE = 1024 * 1024  # 1 MB


# Глобальный Redis клиент для background task
_redis_client: AsyncRedisClient | None = None


def _get_redis_client(redis_url: str) -> AsyncRedisClient:
    """Получить или создать Redis клиент"""
    global _redis_client
    if _redis_client is None:
        _redis_client = AsyncRedisClient(url=redis_url)
    return _redis_client


async def write_to_cache(
    redis_url: str, key: str, body: bytes, status_code: int, content_type: str, ttl: int
) -> None:
    """
    Фоновая задача для записи в Redis.

    Выполняется после отправки ответа клиенту.
    """
    try:
        redis = _get_redis_client(redis_url)

        cache_data = {
            "body": body.decode("utf-8"),
            "status_code": status_code,
            "content_type": content_type,
        }

        await redis.set_json(key, cache_data, ttl)
        logger.debug(f"Cached in background: {key}, TTL={ttl}s")

    except Exception as e:
        logger.error(f"Background cache write failed for {key}: {e}")


class CacheMiddleware(BaseHTTPMiddleware):
    """
    Middleware для кеширования GET-запросов.

    Особенности:
    - Кешируются только GET запросы
    - Запись в кеш происходит в BackgroundTask
    - Разный TTL для разных эндпоинтов
    - Учитывается Authorization header
    """

    def __init__(self, app, redis_url: str):
        super().__init__(app)
        self.redis_url = redis_url
        self.redis = AsyncRedisClient(url=redis_url)
        self.config = CacheConfig()

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Обработка запроса c кешированием"""

        # 1. Кешируем только GET
        if request.method != "GET":
            return await call_next(request)

        path = request.url.path

        # 2. Пропускаем системные пути
        if path in self.config.SYSTEM_PATHS or path.startswith("/docs/"):
            return await call_next(request)

        # 3. Пропускаем некешируемые API пути
        if not self._is_cacheable(path):
            return await call_next(request)

        # 4. Проверяем Cache-Control от клиента
        if self._should_bypass_cache(request):
            response = await call_next(request)
            response.headers["X-Cache"] = "BYPASS"
            return response

        # 5. Формируем ключ кеша
        cache_key = self._generate_cache_key(request)

        # 6. Пробуем прочитать из кеша (fail-safe)
        cached_response = await self._get_from_cache(cache_key)
        if cached_response:
            logger.debug(f"Cache HIT: {path}")
            return cached_response

        # 7. Выполняем реальный запрос
        response = await call_next(request)

        # 8. Кешируем успешные ответы
        if response.status_code == 200:
            return await self._cache_response(request, response, cache_key)

        return response

    def _is_cacheable(self, path: str) -> bool:
        """Проверить, можно ли кешировать путь"""
        for no_cache_path in self.config.NO_CACHE_PATHS:
            if path.startswith(no_cache_path):
                return False
        return path.startswith("/api/")

    def _should_bypass_cache(self, request: Request) -> bool:
        """Проверить, нужно ли пропустить кеш по заголовкам"""
        cache_control = request.headers.get("cache-control", "")
        if "no-cache" in cache_control or "no-store" in cache_control:
            return True
        if request.headers.get("pragma") == "no-cache":
            return True
        return False

    def _generate_cache_key(self, request: Request) -> str:
        """
        Сгенерировать уникальный ключ кеша.

        Учитывает:
        - Путь
        - Query параметры
        - Authorization (разные пользователи = разный кеш)
        """
        parts = [
            request.url.path,
            str(request.url.query),
        ]

        # Для авторизованных запросов добавляем хеш токена
        auth = request.headers.get("authorization", "")
        if auth:
            parts.append(hashlib.md5(auth.encode()).hexdigest()[:16])

        key_source = "|".join(parts)
        key_hash = hashlib.sha256(key_source.encode()).hexdigest()[:32]

        return f"gw_cache:{key_hash}"

    def _get_ttl(self, path: str) -> int:
        """Получить TTL для пути"""
        for pattern, ttl in self.config.TTL_MAP.items():
            if path.startswith(pattern):
                return ttl
        return self.config.DEFAULT_TTL

    async def _get_from_cache(self, key: str) -> Response | None:
        """
        Получить ответ из кеша.

        При ошибке Redis возвращает None (fail-safe).
        """
        try:
            cached = await self.redis.get_json(key)
            if cached:
                return Response(
                    content=cached["body"],
                    status_code=cached["status_code"],
                    headers={"X-Cache": "HIT"},
                    media_type=cached.get("content_type", "application/json"),
                )
            return None
        except Exception as e:
            logger.warning(f"Redis read error: {e}")
            return None

    async def _cache_response(
        self, request: Request, response: Response, cache_key: str
    ) -> Response:
        """
        Создать новый Response c BackgroundTask для кеширования.
        """
        # Читаем тело ответа полностью
        body_parts = []
        async for chunk in response.body_iterator:
            body_parts.append(chunk)
        body = b"".join(body_parts)

        # Проверяем размер
        if len(body) > self.config.MAX_CACHE_SIZE:
            logger.debug(f"Response too large to cache: {len(body)} bytes")
            return Response(
                content=body,
                status_code=response.status_code,
                headers=dict(response.headers),
                media_type=response.media_type,
            )

        path = request.url.path
        ttl = self._get_ttl(path)
        content_type = response.headers.get("content-type", "application/json")

        # Создаём новый Response c заголовком X-Cache: MISS
        headers = dict(response.headers)
        headers["X-Cache"] = "MISS"

        new_response = Response(
            content=body,
            status_code=response.status_code,
            headers=headers,
            media_type=response.media_type,
        )

        # Добавляем фоновую задачу для записи в кеш
        new_response.background = BackgroundTask(
            write_to_cache,
            redis_url=self.redis_url,
            key=cache_key,
            body=body,
            status_code=response.status_code,
            content_type=content_type,
            ttl=ttl,
        )

        return new_response
