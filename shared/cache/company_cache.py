"""Кэш для хранения информации o компаниях"""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from shared.utils.logger import get_logger
from shared.utils.redis_client import RedisClient, get_redis

logger = get_logger(__name__)


# Ключи Redis
COMPANY_EXISTS_KEY = "company:exists:{company_id}"  # Флаг существования
COMPANY_DATA_KEY = "company:data:{company_id}"  # Данные компании (опционально)
COMPANIES_SET_KEY = "companies:all"  # Множество всех ID компаний

# TTL
COMPANY_CACHE_TTL = 3600  # 1 час
NEGATIVE_CACHE_TTL = 300  # 5 минут для "не найдено" (защита от перезапросов)


@dataclass
class CachedCompany:
    """Закэшированные данные компании"""

    company_id: str
    name: str | None = None
    inn: str | None = None
    is_active: bool = True
    cached_at: datetime | None = None


class CompanyCache:
    """
    Кэш компаний в Redis.

    Стратегия:
    - При создании компании: добавляем в кэш
    - При удалении: помечаем как неактивную или удаляем
    - При проверке: сначала кэш, потом HTTP fallback
    """

    def __init__(self, redis_client: RedisClient | None = None):
        self.redis = redis_client or get_redis()

    def _exists_key(self, company_id: str | UUID) -> str:
        """Ключ для проверки существования"""
        return COMPANY_EXISTS_KEY.format(company_id=str(company_id))

    def _data_key(self, company_id: str | UUID) -> str:
        """Ключ для данных компании"""
        return COMPANY_DATA_KEY.format(company_id=str(company_id))

    # ============ Запись в кэш ============

    def add_company(
        self,
        company_id: str | UUID,
        name: str | None = None,
        inn: str | None = None,
        ttl: int = COMPANY_CACHE_TTL,
    ) -> bool:
        """
        Добавить компанию в кэш.

        Args:
            company_id: ID компании
            name: Название компании (опционально)
            inn: ИНН компании (опционально)
            ttl: Время жизни в секундах

        Returns:
            True если успешно
        """
        company_id_str = str(company_id)

        try:
            # Добавляем флаг существования
            self.redis.set(self._exists_key(company_id_str), "1", ttl=ttl)

            # Добавляем в множество всех компаний
            self.redis.sadd(COMPANIES_SET_KEY, company_id_str)

            self.redis.set_json(
                self._data_key(company_id_str),
                {
                    "company_id": company_id_str,
                    "name": name,
                    "inn": inn,
                    "is_active": True,
                },
                ttl=ttl,
            )

            logger.debug(f"Company {company_id_str} added to cache")
            return True

        except Exception as e:
            logger.error(f"Failed to add company {company_id_str} to cache: {e}")
            return False

    def remove_company(self, company_id: str | UUID) -> bool:
        """
        Удалить компанию из кэша.

        Args:
            company_id: ID компании

        Returns:
            True если успешно
        """
        company_id_str = str(company_id)

        try:
            # Удаляем флаг существования
            self.redis.delete(self._exists_key(company_id_str))

            # Удаляем данные
            self.redis.delete(self._data_key(company_id_str))

            # Удаляем из множества
            self.redis.srem(COMPANIES_SET_KEY, company_id_str)

            logger.debug(f"Company {company_id_str} removed from cache")
            return True

        except Exception as e:
            logger.error(f"Failed to remove company {company_id_str} from cache: {e}")
            return False

    def mark_not_found(self, company_id: str | UUID) -> bool:
        """
        Пометить что компания не найдена (negative caching).
        Предотвращает повторные HTTP запросы для несуществующих компаний.

        Args:
            company_id: ID компании

        Returns:
            True если успешно
        """
        company_id_str = str(company_id)

        try:
            # Сохраняем c коротким TTL
            self.redis.set(
                self._exists_key(company_id_str),
                "0",  # "0" = не существует
                ttl=NEGATIVE_CACHE_TTL,
            )
            logger.debug(f"Company {company_id_str} marked as not found in cache")
            return True

        except Exception as e:
            logger.error(f"Failed to mark company {company_id_str} as not found: {e}")
            return False

    # ============ Чтение из кэша ============

    def check_exists(self, company_id: str | UUID) -> bool | None:
        """
        Проверить существование компании в кэше.

        Args:
            company_id: ID компании

        Returns:
            True - существует
            False - точно не существует (negative cache)
            None - неизвестно (нужен HTTP запрос)
        """
        company_id_str = str(company_id)

        try:
            value = self.redis.get(self._exists_key(company_id_str))

            if value is None:
                # Нет в кэше - неизвестно
                return None
            elif value == "1":
                # Существует
                return True
            elif value == "0":
                # Negative cache - не существует
                return False
            else:
                # Неожиданное значение
                logger.warning(
                    f"Unexpected cache value for company {company_id_str}: {value}"
                )
                return None

        except Exception as e:
            logger.error(f"Failed to check company {company_id_str} in cache: {e}")
            return None

    def get_company_data(self, company_id: str | UUID) -> CachedCompany | None:
        """
        Получить данные компании из кэша.

        Args:
            company_id: ID компании

        Returns:
            Данные компании или None
        """
        company_id_str = str(company_id)

        try:
            data = self.redis.get_json(self._data_key(company_id_str))
            if data:
                return CachedCompany(
                    company_id=data.get("company_id", company_id_str),
                    name=data.get("name"),
                    inn=data.get("inn"),
                    is_active=data.get("is_active", True),
                )
            return None

        except Exception as e:
            logger.error(f"Failed to get company {company_id_str} data from cache: {e}")
            return None

    def get_all_company_ids(self) -> set[str]:
        """
        Получить все ID компаний из кэша.

        Returns:
            Множество ID компаний
        """
        try:
            return self.redis.smembers(COMPANIES_SET_KEY)
        except Exception as e:
            logger.error(f"Failed to get all company IDs from cache: {e}")
            return set()

    # ============ Утилиты ============

    def refresh_ttl(self, company_id: str | UUID, ttl: int = COMPANY_CACHE_TTL) -> bool:
        """Обновить TTL для компании"""
        company_id_str = str(company_id)

        try:
            self.redis.expire(self._exists_key(company_id_str), ttl)
            self.redis.expire(self._data_key(company_id_str), ttl)
            return True
        except Exception as e:
            logger.error(f"Failed to refresh TTL for company {company_id_str}: {e}")
            return False

    def clear_all(self) -> bool:
        """Очистить весь кэш компаний (для тестов/миграций)"""
        try:
            # Получаем все ID
            company_ids = self.get_all_company_ids()

            # Удаляем ключи каждой компании
            for company_id in company_ids:
                self.redis.delete(self._exists_key(company_id))
                self.redis.delete(self._data_key(company_id))

            # Удаляем множество
            self.redis.delete(COMPANIES_SET_KEY)

            logger.info(f"Cleared cache for {len(company_ids)} companies")
            return True

        except Exception as e:
            logger.error(f"Failed to clear company cache: {e}")
            return False


# Глобальный экземпляр
_cache_instance: CompanyCache | None = None


def get_company_cache() -> CompanyCache:
    """Получить глобальный экземпляр кэша компаний"""
    global _cache_instance
    if _cache_instance is None:
        _cache_instance = CompanyCache()
    return _cache_instance
