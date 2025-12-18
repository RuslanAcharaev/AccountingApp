"""Сервис для работы c компаниями"""

from uuid import UUID

from sqlalchemy.orm import Session

from app.repositories.company_repository import CompanyRepository
from app.schemas.user import CompanyCreate, CompanyUpdate
from shared.models.events import (
    CompanyCreatedEvent,
    CompanyDeletedEvent,
    CompanyUpdatedEvent,
)
from shared.utils.exceptions import ValidationError
from shared.utils.kafka_producer import send_event
from shared.utils.logger import get_logger

logger = get_logger(__name__)


class CompanyService:
    """Сервис для бизнес-логики работы c компаниями"""

    def __init__(self, db: Session):
        self.repository = CompanyRepository(db)

    def create_company(self, company_data: CompanyCreate) -> dict:
        """Создать новую компанию"""
        # Проверяем, не существует ли уже компания c таким ИНН
        if company_data.inn:
            existing_company = self.repository.get_by_inn(company_data.inn)
            if existing_company:
                raise ValidationError(
                    "Company with this INN already exists", field="inn"
                )

        # Создаем компанию
        company = self.repository.create(
            name=company_data.name,
            tax_system=company_data.tax_system,
            inn=company_data.inn,
            director_name=company_data.director_name,
            legal_address=company_data.legal_address,
        )

        # Отправляем событие o создании компании
        event = CompanyCreatedEvent(
            company_id=company.id,
            name=company.name,
            inn=company.inn,
            tax_system=company.tax_system,
            source_service="users-service",
        )
        send_event(event, topic="companies", key=str(company.id))
        logger.info(f"Sent company.created event for company {company.id}")

        return {
            "id": company.id,
            "name": company.name,
            "tax_system": company.tax_system,
            "inn": company.inn,
            "director_name": company.director_name,
            "legal_address": company.legal_address,
            "is_active": company.is_active,
            "created_at": company.created_at,
        }

    def get_company(self, company_id: UUID) -> dict:
        """Получить компанию по ID"""
        company = self.repository.get_by_id(company_id)
        if not company:
            from shared.utils.exceptions import NotFoundError

            raise NotFoundError("Company", str(company_id))

        return {
            "id": company.id,
            "name": company.name,
            "tax_system": company.tax_system,
            "inn": company.inn,
            "director_name": company.director_name,
            "legal_address": company.legal_address,
            "is_active": company.is_active,
            "created_at": company.created_at,
            "updated_at": company.updated_at,
        }

    def update_company(self, company_id: UUID, company_data: CompanyUpdate) -> dict:
        """Обновить компанию"""
        update_data = company_data.model_dump(exclude_unset=True)

        # Если обновляется ИНН, проверяем уникальность
        if "inn" in update_data and update_data["inn"]:
            existing_company = self.repository.get_by_inn(update_data["inn"])
            if existing_company and existing_company.id != company_id:
                raise ValidationError(
                    "Company with this INN already exists", field="inn"
                )

        company = self.repository.update(company_id, **update_data)

        # Отправляем событие o6 обновлении компании
        event = CompanyUpdatedEvent(
            company_id=company.id,
            name=update_data.get("name"),
            inn=update_data.get("inn"),
            tax_system=update_data.get("tax_system"),
            is_active=update_data.get("is_active"),
            source_service="users-service",
        )
        send_event(event, topic="companies", key=str(company.id))
        logger.info(f"Sent company.updated event for company {company.id}")

        return {
            "id": company.id,
            "name": company.name,
            "tax_system": company.tax_system,
            "inn": company.inn,
            "director_name": company.director_name,
            "legal_address": company.legal_address,
            "is_active": company.is_active,
            "updated_at": company.updated_at,
        }

    def delete_company(self, company_id: UUID) -> bool:
        """Удалить компанию"""
        # Получаем компанию перед удалением для события
        company = self.repository.get_by_id(company_id)
        if not company:
            from shared.utils.exceptions import NotFoundError

            raise NotFoundError("Company", str(company_id))

        result = self.repository.delete(company_id)

        # Отправляем событие o6 удалении компании
        if result:
            event = CompanyDeletedEvent(
                company_id=company_id,
                source_service="users-service",
            )
            send_event(event, topic="companies", key=str(company_id))
            logger.info(f"Sent company.deleted event for company {company_id}")

        return result

    def get_all_companies(self, skip: int = 0, limit: int = 100) -> list[dict]:
        """Получить все компании"""
        companies = self.repository.get_all(skip=skip, limit=limit)
        return [
            {
                "id": company.id,
                "name": company.name,
                "tax_system": company.tax_system,
                "inn": company.inn,
                "is_active": company.is_active,
                "created_at": company.created_at,
            }
            for company in companies
        ]
