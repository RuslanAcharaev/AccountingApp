"""
Rate Limiting middleware на базе Redis (Sliding Window Counter)
"""

import time
from typing import Callable, ClassVar

from fastapi import Request, Response, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from shared.utils.logger import get_logger
from shared.utils.redis_client import AsyncRedisClient

logger = get_logger(__name__)


class RateLimitConfig:
    """Конфигурация лимитов для разных типов эндпоинтов"""

    # Формат: (requests, window_seconds)
    DEFAULT = (100, 60)  # 100 запросов в минуту
    AUTH = (20, 60)  # 20 попыток логина в минуту
    REPORTS = (10, 60)  # 10 отчётов в минуту (тяжёлые операции)
    WRITE_OPERATIONS = (50, 60)  # 50 POST/PUT/DELETE в минуту

    # Маппинг путей на конфигурацию
    PATH_LIMITS: ClassVar[dict[str, tuple[int, int]]] = {
        "/api/v1/auth/login": AUTH,
        "/api/v1/auth/register": AUTH,
        "/api/v1/reports": REPORTS,
    }

    # Пути, которые не лимитируем
    EXCLUDED_PATHS: ClassVar[set[str]] = {
        "/health",
        "/ready",
        "/docs",
        "/redoc",
        "/openapi.json",
        "/",
    }


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Middleware для ограничения количества запросов.

    Использует алгоритм Sliding Window Counter через Redis.
    """

    def __init__(self, app, redis_url: str):
        super().__init__(app)
        self.redis = AsyncRedisClient(url=redis_url)
        self.config = RateLimitConfig()

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Проверка rate limit перед обработкой запроса"""

        path = request.url.path

        # Пропускаем исключённые пути
        if path in self.config.EXCLUDED_PATHS:
            return await call_next(request)

        # Получаем идентификатор клиента
        client_id = self._get_client_id(request)

        # Определяем лимиты для данного запроса
        limit, window = self._get_limits(path, request.method)

        # Проверяем лимит
        is_allowed, current_count, reset_time = await self._check_rate_limit(
            client_id, path, limit, window
        )

        if not is_allowed:
            logger.warning(
                f"Rate limit exceeded for {client_id} on {path}: "
                f"{current_count}/{limit} requests"
            )
            return self._rate_limit_response(limit, window, reset_time)

        # Выполняем запрос
        response = await call_next(request)

        # Добавляем заголовки rate limit в ответ
        response.headers["X-RateLimit-Limit"] = str(limit)
        response.headers["X-RateLimit-Remaining"] = str(max(0, limit - current_count))
        response.headers["X-RateLimit-Reset"] = str(reset_time)

        return response

    def _get_client_id(self, request: Request) -> str:
        """
        Получить идентификатор клиента для rate limiting.

        Приоритет:
        1. User ID из токена (если авторизован)
        2. X-Forwarded-For (если за прокси)
        3. IP адрес клиента
        """
        # Проверяем Authorization header на наличие user_id
        auth_header = request.headers.get("authorization", "")
        if auth_header.startswith("Bearer "):
            # Используем хеш токена как идентификатор
            token_hash = str(hash(auth_header))[:16]
            return f"user:{token_hash}"

        # Для неавторизованных - по IP
        forwarded_for = request.headers.get("x-forwarded-for")
        if forwarded_for:
            client_ip = forwarded_for.split(",")[0].strip()
        else:
            client_ip = request.client.host if request.client else "unknown"

        return f"ip:{client_ip}"

    def _get_limits(self, path: str, method: str) -> tuple[int, int]:
        """Получить лимиты для пути и метода"""

        # Проверяем конкретный путь
        for pattern, limits in self.config.PATH_LIMITS.items():
            if path.startswith(pattern):
                return limits

        # Для write-операций используем отдельный лимит
        if method in ("POST", "PUT", "PATCH", "DELETE"):
            return self.config.WRITE_OPERATIONS

        return self.config.DEFAULT

    async def _check_rate_limit(
        self, client_id: str, path: str, limit: int, window: int
    ) -> tuple[bool, int, int]:
        """
        Проверить rate limit используя Sliding Window Counter.

        Returns:
            Tuple (is_allowed, current_count, reset_timestamp)
        """
        now = int(time.time())
        window_start = now - window
        reset_time = now + window

        # Ключ для Redis: rate_limit:{client_id}:{path_hash}
        path_hash = str(hash(tuple(path.split("/")[:4])))[:8]
        key = f"rate_limit:{client_id}:{path_hash}"

        try:
            async with self.redis.get_client() as client:
                # Используем sorted set c timestamp как score
                pipe = client.pipeline()

                # Удаляем старые записи
                pipe.zremrangebyscore(key, 0, window_start)

                # Добавляем текущий запрос
                pipe.zadd(key, {f"{now}:{time.time_ns()}": now})

                # Получаем количество запросов в окне
                pipe.zcard(key)

                # Устанавливаем TTL на ключ
                pipe.expire(key, window + 10)

                results = await pipe.execute()
                current_count = results[2]

                is_allowed = current_count <= limit
                return is_allowed, current_count, reset_time

        except Exception as e:
            logger.error(f"Redis error in rate limit check: {e}")
            # При ошибке Redis пропускаем запрос (fail open)
            return True, 0, reset_time

    def _rate_limit_response(
        self, limit: int, window: int, reset_time: int
    ) -> JSONResponse:
        """Сформировать ответ 429 Too Many Requests"""
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content={
                "error": "Too many requests",
                "message": f"Rate limit exceeded. Maximum {limit} requests per {window} seconds.",
                "retry_after": window,
            },
            headers={
                "X-RateLimit-Limit": str(limit),
                "X-RateLimit-Remaining": "0",
                "X-RateLimit-Reset": str(reset_time),
                "Retry-After": str(window),
            },
        )
