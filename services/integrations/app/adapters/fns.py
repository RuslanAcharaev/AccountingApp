"""Mock-адаптер для ФНС"""

import asyncio
import random
from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import ClassVar, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel

from shared.utils.logger import get_logger

logger = get_logger(__name__)


class SubmissionStatus(str, Enum):
    """Статусы подачи декларации"""

    RECEIVED = "received"  # Получена
    PROCESSING = "processing"  # B обработке
    ACCEPTED = "accepted"  # Принята
    REJECTED = "rejected"  # Отклонена


class TaxDeclarationSubmission(BaseModel):
    """Данные для подачи декларации"""

    report_id: UUID
    company_id: UUID
    company_inn: str
    declaration_type: str
    period_code: str
    tax_amount: Decimal
    income_amount: Decimal


class SubmissionResult(BaseModel):
    """Результат подачи"""

    submission_id: str
    status: SubmissionStatus
    message: str
    received_at: datetime


class SubmissionStatusResponse(BaseModel):
    """Статус заявки"""

    submission_id: str
    status: SubmissionStatus
    message: str
    errors: list[str] = []
    accepted_at: Optional[datetime] = None


class FNSAdapter:
    """
    Mock-адаптер для имитации взаимодействия c ФНС.

    Имитирует:
    - Подачу декларации
    - Проверку статуса (processing -> accepted)
    - Редкие отклонения
    """

    # Хранилище заявок (in-memory)
    _submissions: ClassVar[dict[str, dict]] = {}

    # Количество проверок до принятия
    CHECKS_UNTIL_ACCEPTED = 3

    # Вероятность отклонения
    REJECTION_PROBABILITY = 0.05

    POSSIBLE_ERRORS = (
        "Неверный ИНН",
        "Некорректный период",
        "Декларация за этот период уже подана",
        "Ошибка в расчёте налоговой базы",
    )

    async def submit_declaration(
        self,
        submission: TaxDeclarationSubmission,
    ) -> SubmissionResult:
        """
        Подать декларацию в ФНС.

        Возвращает ID заявки для последующей проверки статуса.
        """
        logger.info(
            f"Submitting declaration for company {submission.company_inn}, "
            f"period {submission.period_code}, tax amount {submission.tax_amount}"
        )

        # Имитация задержки
        await asyncio.sleep(1.0)

        # Генерируем ID заявки
        submission_id = (
            f"FNS-{datetime.utcnow().strftime('%Y%m%d')}-{uuid4().hex[:8].upper()}"
        )

        # Сохраняем заявку
        self._submissions[submission_id] = {
            "submission": submission.model_dump(mode="json"),
            "status": SubmissionStatus.RECEIVED,
            "check_count": 0,
            "received_at": datetime.utcnow(),
            "will_reject": random.random() < self.REJECTION_PROBABILITY,
        }

        logger.info(f"Declaration submitted: {submission_id}")

        return SubmissionResult(
            submission_id=submission_id,
            status=SubmissionStatus.RECEIVED,
            message="Декларация получена и поставлена в очередь на обработку",
            received_at=datetime.utcnow(),
        )

    async def check_status(
        self,
        submission_id: str,
    ) -> SubmissionStatusResponse:
        """
        Проверить статус заявки.

        Имитирует постепенный переход:
        received -> processing -> accepted/rejected
        """
        logger.info(f"Checking status for submission {submission_id}")

        await asyncio.sleep(0.5)

        if submission_id not in self._submissions:
            return SubmissionStatusResponse(
                submission_id=submission_id,
                status=SubmissionStatus.REJECTED,
                message="Заявка не найдена",
                errors=["Неизвестный ID заявки"],
            )

        data = self._submissions[submission_id]
        data["check_count"] += 1

        # Логика перехода статусов
        if data["status"] == SubmissionStatus.RECEIVED:
            data["status"] = SubmissionStatus.PROCESSING
            return SubmissionStatusResponse(
                submission_id=submission_id,
                status=SubmissionStatus.PROCESSING,
                message="Декларация в обработке",
            )

        if data["status"] == SubmissionStatus.PROCESSING:
            if data["check_count"] >= self.CHECKS_UNTIL_ACCEPTED:
                # Проверяем, будет ли отклонение
                if data["will_reject"]:
                    data["status"] = SubmissionStatus.REJECTED
                    error = random.choice(self.POSSIBLE_ERRORS)
                    return SubmissionStatusResponse(
                        submission_id=submission_id,
                        status=SubmissionStatus.REJECTED,
                        message="Декларация отклонена",
                        errors=[error],
                    )
                else:
                    data["status"] = SubmissionStatus.ACCEPTED
                    data["accepted_at"] = datetime.utcnow()
                    return SubmissionStatusResponse(
                        submission_id=submission_id,
                        status=SubmissionStatus.ACCEPTED,
                        message="Декларация принята",
                        accepted_at=data["accepted_at"],
                    )
            else:
                return SubmissionStatusResponse(
                    submission_id=submission_id,
                    status=SubmissionStatus.PROCESSING,
                    message=f"Декларация в обработке (проверка {data['check_count']})",
                )

        # Уже в финальном статусе
        return SubmissionStatusResponse(
            submission_id=submission_id,
            status=data["status"],
            message="Обработка завершена",
            accepted_at=data.get("accepted_at"),
        )

    async def validate_inn(self, inn: str) -> dict:
        """
        Проверить ИНН (mock).

        Возвращает информацию o компании.
        """
        logger.info(f"Validating INN: {inn}")

        await asyncio.sleep(0.5)

        # Mock база компаний
        companies = {
            "7707083893": {
                "name": "ПАО СБЕРБАНК",
                "status": "active",
                "registration_date": "1991-06-20",
            },
            "7736207543": {
                "name": 'OOO "ЯНДЕКС"',
                "status": "active",
                "registration_date": "2000-08-04",
            },
            "7710140679": {
                "name": "ПАО ГАЗПРОМ",
                "status": "active",
                "registration_date": "1993-07-08",
            },
        }

        if inn in companies:
            return {
                "found": True,
                "inn": inn,
                **companies[inn],
            }

        # Для любого "правильного" ИНН возвращаем mock
        if len(inn) in (10, 12) and inn.isdigit():
            return {
                "found": True,
                "inn": inn,
                "name": f"OOO Компания {inn[-4:]}",
                "status": "active",
                "registration_date": "2020-01-01",
            }

        return {
            "found": False,
            "inn": inn,
            "error": "ИНН не найден в реестре",
        }


# Глобальный экземпляр
fns_adapter = FNSAdapter()
