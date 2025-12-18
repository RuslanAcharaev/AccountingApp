"""Репозиторий для работы c компаниями"""

from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.user import Company
from shared.utils.exceptions import NotFoundError


class CompanyRepository:
    """Репозиторий для CRUD операций c компаниями"""

    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        name: str,
        tax_system: str,
        inn: Optional[str] = None,
        director_name: Optional[str] = None,
        legal_address: Optional[str] = None,
    ) -> Company:
        """Создать новую компанию"""
        company = Company(
            name=name,
            tax_system=tax_system,
            inn=inn,
            director_name=director_name,
            legal_address=legal_address,
        )
        self.db.add(company)
        self.db.commit()
        self.db.refresh(company)
        return company

    def get_by_id(self, company_id: UUID) -> Optional[Company]:
        """Получить компанию по ID"""
        return self.db.query(Company).filter(Company.id == company_id).first()

    def get_by_inn(self, inn: str) -> Optional[Company]:
        """Получить компанию по ИНН"""
        return self.db.query(Company).filter(Company.inn == inn).first()

    def get_all(self, skip: int = 0, limit: int = 100) -> list[Company]:
        """Получить все компании"""
        return self.db.query(Company).offset(skip).limit(limit).all()

    def update(self, company_id: UUID, **kwargs) -> Company:
        """Обновить компанию"""
        company = self.get_by_id(company_id)
        if not company:
            raise NotFoundError("Company", str(company_id))

        for key, value in kwargs.items():
            if hasattr(company, key) and value is not None:
                setattr(company, key, value)

        self.db.commit()
        self.db.refresh(company)
        return company

    def delete(self, company_id: UUID) -> bool:
        """Удалить компанию"""
        company = self.get_by_id(company_id)
        if not company:
            raise NotFoundError("Company", str(company_id))

        self.db.delete(company)
        self.db.commit()
        return True

    def activate(self, company_id: UUID) -> Company:
        """Активировать компанию"""
        return self.update(company_id, is_active=True)

    def deactivate(self, company_id: UUID) -> Company:
        """Деактивировать компанию"""
        return self.update(company_id, is_active=False)
