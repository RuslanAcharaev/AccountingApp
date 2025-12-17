"""Redis клиенты для кэширования (синхронный и асинхронный)"""
from __future__ import annotations

import json
from contextlib import asynccontextmanager
from typing import AsyncIterator

import redis
import redis.asyncio as aioredis

from shared.utils.config import get_redis_url
from shared.utils.logger import get_logger

logger = get_logger(__name__)


class RedisClient:
    """Синхронный клиент для работы c Redis"""

    def __init__(
        self,
        url: str | None = None,
        decode_responses: bool = True,
    ):
        """
        Инициализация Redis клиента.

        Args:
            url: URL Redis (по умолчанию из настроек)
            decode_responses: Декодировать ответы в строки
        """
        self.url = url or get_redis_url()
        self.decode_responses = decode_responses
        self._client: redis.Redis | None = None

    def _get_client(self) -> redis.Redis:
        """Получить или создать Redis клиент"""
        if self._client is None:
            self._client = redis.from_url(
                self.url, decode_responses=self.decode_responses
            )
        return self._client

    def ping(self) -> bool:
        """Проверить соединение c Redis"""
        try:
            return self._get_client().ping() and self._client is not None
        except redis.RedisError as e:
            logger.error(f"Redis ping failed: {e}")
            return False

    # ============ Строковые операции ============

    def set(
        self,
        key: str,
        value: str | int | float,
        ttl: int | None = None,
    ) -> bool:
        """
        Установить значение.

        Args:
            key: Ключ
            value: Значение
            ttl: Время жизни в секундах (опционально)

        Returns:
            True если успешно
        """
        try:
            client = self._get_client()
            if ttl:
                return bool(client.setex(key, ttl, value))
            return bool(client.set(key, value))
        except redis.RedisError as e:
            logger.error(f"Redis SET error for key {key}: {e}")
            return False

    def get(self, key: str) -> str | None:
        """
        Получить значение.

        Args:
            key: Ключ

        Returns:
            Значение или None
        """
        try:
            return self._get_client().get(key)
        except redis.RedisError as e:
            logger.error(f"Redis GET error for key {key}: {e}")
            return None

    def delete(self, *keys: str) -> int:
        """
        Удалить ключи.

        Args:
            keys: Ключи для удаления

        Returns:
            Количество удалённых ключей
        """
        try:
            return self._get_client().delete(*keys)
        except redis.RedisError as e:
            logger.error(f"Redis DELETE error for keys {keys}: {e}")
            return 0

    def exists(self, *keys: str) -> int:
        """
        Проверить существование ключей.

        Args:
            keys: Ключи для проверки

        Returns:
            Количество существующих ключей
        """
        try:
            return self._get_client().exists(*keys)
        except redis.RedisError as e:
            logger.error(f"Redis EXISTS error for keys {keys}: {e}")
            return 0

    # ============ JSON операции ============

    def set_json(
        self,
        key: str,
        value: dict | list,
        ttl: int | None = None,
    ) -> bool:
        """Сохранить JSON объект"""
        try:
            json_str = json.dumps(value, default=str)
            return self.set(key, json_str, ttl)
        except (TypeError, json.JSONDecodeError) as e:
            logger.error(f"JSON serialization error for key {key}: {e}")
            return False

    def get_json(self, key: str) -> dict | list | None:
        """Получить JSON объект"""
        try:
            value = self.get(key)
            if value is None:
                return None
            return json.loads(value)
        except json.JSONDecodeError as e:
            logger.error(f"JSON deserialization error for key {key}: {e}")
            return None

    # ============ Set операции (для множеств ID) ============

    def sadd(self, key: str, *values: str) -> int:
        """Добавить элементы в множество"""
        try:
            return self._get_client().sadd(key, *values)
        except redis.RedisError as e:
            logger.error(f"Redis SADD error for key {key}: {e}")
            return 0

    def srem(self, key: str, *values: str) -> int:
        """Удалить элементы из множества"""
        try:
            return self._get_client().srem(key, *values)
        except redis.RedisError as e:
            logger.error(f"Redis SREM error for key {key}: {e}")
            return 0

    def sismember(self, key: str, value: str) -> bool:
        """Проверить принадлежность к множеству"""
        try:
            return bool(self._get_client().sismember(key, value))
        except redis.RedisError as e:
            logger.error(f"Redis SISMEMBER error for key {key}: {e}")
            return False

    def smembers(self, key: str) -> set[str]:
        """Получить все элементы множества"""
        try:
            return self._get_client().smembers(key)
        except redis.RedisError as e:
            logger.error(f"Redis SMEMBERS error for key {key}: {e}")
            return set()

    # ============ Управление TTL ============

    def expire(self, key: str, ttl: int) -> bool:
        """Установить TTL для ключа"""
        try:
            return bool(self._get_client().expire(key, ttl))
        except redis.RedisError as e:
            logger.error(f"Redis EXPIRE error for key {key}: {e}")
            return False

    def ttl(self, key: str) -> int:
        """Получить TTL ключа (-1 = нет TTL, -2 = не существует)"""
        try:
            return self._get_client().ttl(key)
        except redis.RedisError as e:
            logger.error(f"Redis TTL error for key {key}: {e}")
            return -2

    def close(self) -> None:
        """Закрыть соединение"""
        if self._client:
            self._client.close()
            self._client = None
            logger.info("Redis connection closed")


class AsyncRedisClient:
    """
    Асинхронный клиент для работы c Redis.

    Используется в async контексте (FastAPI middleware, async handlers).
    """

    def __init__(
        self,
        url: str | None = None,
        decode_responses: bool = True,
        max_connections: int = 20,
    ):
        """
        Инициализация async Redis клиента.

        Args:
            url: URL Redis (по умолчанию из настроек)
            decode_responses: Декодировать ответы в строки
            max_connections: Максимум соединений в пуле
        """
        self.url = url or get_redis_url()
        self.decode_responses = decode_responses
        self.max_connections = max_connections
        self._pool: aioredis.ConnectionPool | None = None

    def _get_pool(self) -> aioredis.ConnectionPool:
        """Получить или создать пул соединений"""
        if self._pool is None:
            self._pool = aioredis.ConnectionPool.from_url(
                self.url,
                max_connections=self.max_connections,
                decode_responses=self.decode_responses,
            )
        return self._pool

    @asynccontextmanager
    async def get_client(self) -> AsyncIterator[aioredis.Redis]:
        """
        Получить Redis клиент как async context manager.

        Usage:
            async with redis.get_client() as client:
                await client.get("key")
        """
        client = aioredis.Redis(connection_pool=self._get_pool())
        try:
            yield client
        finally:
            await client.aclose()

    async def ping(self) -> bool:
        """Проверить соединение c Redis"""
        try:
            async with self.get_client() as client:
                return await client.ping()
        except aioredis.RedisError as e:
            logger.error(f"Async Redis ping failed: {e}")
            return False

    # ============ Строковые операции ============

    async def set(
        self,
        key: str,
        value: str | int | float,
        ttl: int | None = None,
    ) -> bool:
        """Установить значение"""
        try:
            async with self.get_client() as client:
                if ttl:
                    return bool(await client.setex(key, ttl, value))
                return bool(await client.set(key, value))
        except aioredis.RedisError as e:
            logger.error(f"Async Redis SET error for key {key}: {e}")
            return False

    async def get(self, key: str) -> str | None:
        """Получить значение"""
        try:
            async with self.get_client() as client:
                return await client.get(key)
        except aioredis.RedisError as e:
            logger.error(f"Async Redis GET error for key {key}: {e}")
            return None

    async def delete(self, *keys: str) -> int:
        """Удалить ключи"""
        try:
            async with self.get_client() as client:
                return await client.delete(*keys)
        except aioredis.RedisError as e:
            logger.error(f"Async Redis DELETE error for keys {keys}: {e}")
            return 0

    async def exists(self, *keys: str) -> int:
        """Проверить существование ключей"""
        try:
            async with self.get_client() as client:
                return await client.exists(*keys)
        except aioredis.RedisError as e:
            logger.error(f"Async Redis EXISTS error for keys {keys}: {e}")
            return 0

    # ============ JSON операции ============

    async def set_json(
        self,
        key: str,
        value: dict | list,
        ttl: int | None = None,
    ) -> bool:
        """Сохранить JSON объект"""
        try:
            json_str = json.dumps(value, default=str)
            return await self.set(key, json_str, ttl)
        except (TypeError, json.JSONDecodeError) as e:
            logger.error(f"JSON serialization error for key {key}: {e}")
            return False

    async def get_json(self, key: str) -> dict | list | None:
        """Получить JSON объект"""
        try:
            value = await self.get(key)
            if value is None:
                return None
            return json.loads(value)
        except json.JSONDecodeError as e:
            logger.error(f"JSON deserialization error for key {key}: {e}")
            return None

    # ============ Управление TTL ============

    async def expire(self, key: str, ttl: int) -> bool:
        """Установить TTL для ключа"""
        try:
            async with self.get_client() as client:
                return bool(await client.expire(key, ttl))
        except aioredis.RedisError as e:
            logger.error(f"Async Redis EXPIRE error for key {key}: {e}")
            return False

    async def close(self) -> None:
        """Закрыть пул соединений"""
        if self._pool:
            await self._pool.disconnect()
            self._pool = None
            logger.info("Async Redis connection pool closed")


_redis_instance: RedisClient | None = None
_async_redis_instance: AsyncRedisClient | None = None


def get_redis() -> RedisClient:
    """Получить глобальный синхронный Redis клиент"""
    global _redis_instance
    if _redis_instance is None:
        _redis_instance = RedisClient()
    return _redis_instance


def get_async_redis() -> AsyncRedisClient:
    """Получить глобальный асинхронный Redis клиент"""
    global _async_redis_instance
    if _async_redis_instance is None:
        _async_redis_instance = AsyncRedisClient()
    return _async_redis_instance
