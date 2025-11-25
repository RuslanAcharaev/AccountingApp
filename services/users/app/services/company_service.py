"""Сервис для работы c компаниями"""

from uuid import UUID

from sqlalchemy.orm import Session

from app.repositories.company_repository import CompanyRepository
from app.schemas.user import CompanyCreate, CompanyUpdate
from shared.utils.exceptions import ValidationError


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
        return self.repository.delete(company_id)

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
