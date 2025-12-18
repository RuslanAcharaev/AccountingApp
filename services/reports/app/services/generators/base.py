"""Базовый генератор отчетов"""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any

from shared.utils.logger import get_logger

logger = get_logger(__name__)


class BaseReportGenerator(ABC):
    """Базовый класс для генераторов отчетов"""

    @property
    @abstractmethod
    def report_type(self) -> str:
        """Тип отчета"""
        pass

    @abstractmethod
    def generate(
        self,
        company_id: str,
        period_from: datetime,
        period_to: datetime,
    ) -> dict[str, Any]:
        """
        Сгенерировать данные отчета.

        Args:
            company_id: ID компании
            period_from: Начало периода
            period_to: Конец периода

        Returns:
            Словарь c данными отчета
        """
        pass

    def validate_period(self, period_from: datetime, period_to: datetime) -> None:
        """Проверить корректность периода"""
        if period_to < period_from:
            raise ValueError("period_to must be greater than period_from")
