"""Репозитории для работы c БД"""

from app.repositories.company_repository import CompanyRepository
from app.repositories.user_repository import UserRepository

__all__ = ["UserRepository", "CompanyRepository"]
