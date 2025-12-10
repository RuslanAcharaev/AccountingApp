"""HTTP клиент для работы c Users Service"""

from uuid import UUID

import httpx

from shared.cache.company_cache import CachedCompany, CompanyCache, get_company_cache
from shared.utils.exceptions import NotFoundError, ValidationError
from shared.utils.http_client import HTTPClient, ServiceUnavailableException
from shared.utils.logger import get_logger

logger = get_logger(__name__)


class UsersClient:
    """HTTP клиент для взаимодействия c Users Service"""

    def __init__(
        self,
        base_url: str = "http://users-service:8000",
        cache: CompanyCache | None = None,
    ):
        """
        Инициализация клиента.

        Args:
            base_url: Базовый URL Users Service
        """
        self.client = HTTPClient(base_url=base_url, timeout=5.0, max_retries=3)
        self.cache = cache or get_company_cache()

    def validate_company(self, company_id: UUID) -> bool:
        """
        Проверить существование компании.
        Порядок проверки:
        1. Redis кэш
        2. HTTP запрос (если cache miss)
        3. Сохранение результата в кэш

        Args:
            company_id: ID компании для проверки

        Returns:
            Данные компании, если она существует

        Raises:
            NotFoundError: Если компания не найдена
            ValidationError: Если произошла ошибка валидации
            ServiceUnavailableException: Если сервис недоступен
        """

        # Проверяем в кэше
        cached = self.cache.check_exists(company_id)

        if cached is True:
            logger.debug(f"Company {company_id} found in cache")
            return True
        elif cached is False:
            logger.debug(f"Company {company_id} not found (negative cache)")
            return False

        logger.debug(f"Company {company_id} not found in cache, making HTTP request")

        # Если нет в кэше, делаем HTTP запрос
        try:
            response = self.client.get(f"/api/v1/companies/{company_id}")
            if response.status_code == 200:
                data = response.json()
                self.cache.add_company(company_id, data["name"], data["inn"])
                logger.info(f"Company {company_id} validated successfully")
                return True
            elif response.status_code == 404:
                self.cache.mark_not_found(company_id)
                logger.info(f"Company {company_id} not found, cached negative result")
                return False
            else:
                logger.warning(
                    f"Unexpected response from users-service: {response.status_code} checking company {company_id}"
                )
                return False
        except ServiceUnavailableException as e:
            logger.error(f"Users service unavailable: {e}")
            raise ValidationError(
                "Users service is unavailable, cannot validate company",
                field="company_id",
            ) from e
        except httpx.HTTPError as e:
            logger.error(f"HTTP error validating company {company_id}: {e}")
            raise ValidationError(
                f"Error validating company: {e!s}",
                field="company_id",
            ) from e

    def get_company(self, company_id: UUID) -> CachedCompany:
        """
        Получить данные компании.

        Args:
            company_id: ID компании

        Returns:
            CachedCompany: Данные компании

        Raises:
            NotFoundError: Если компания не найдена
            ServiceUnavailableException: Если сервис недоступен
        """
        success = self.validate_company(company_id)
        if not success:
            raise NotFoundError("Company", str(company_id))
        return self.cache.get_company_data(company_id)

    def close(self) -> None:
        """Закрыть HTTP клиент"""
        if self.client:
            self.client.close()
            self.client = None
