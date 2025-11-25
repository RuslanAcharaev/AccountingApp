"""API endpoints для управления компаниями"""

from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.schemas.user import CompanyCreate, CompanyResponse, CompanyUpdate
from app.services.company_service import CompanyService
from shared.database.session import get_db
from shared.utils.exceptions import NotFoundError, ValidationError

router = APIRouter(prefix="/api/v1/companies", tags=["companies"])


def get_company_service(db: Session = Depends(get_db)) -> CompanyService:
    """Dependency для получения CompanyService"""
    return CompanyService(db)


@router.post("", response_model=CompanyResponse, status_code=status.HTTP_201_CREATED)
async def create_company(
    company_data: CompanyCreate,
    service: CompanyService = Depends(get_company_service),
):
    """Создать новую компанию"""
    try:
        company = service.create_company(company_data)
        return company
    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=e.message
        ) from e


@router.get("/{company_id}", response_model=CompanyResponse)
async def get_company(
    company_id: UUID,
    service: CompanyService = Depends(get_company_service),
):
    """Получить компанию по ID"""
    try:
        company = service.get_company(company_id)
        return company
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=e.message
        ) from e


@router.put("/{company_id}", response_model=CompanyResponse)
async def update_company(
    company_id: UUID,
    company_data: CompanyUpdate,
    service: CompanyService = Depends(get_company_service),
):
    """Обновить компанию"""
    try:
        company = service.update_company(company_id, company_data)
        return company
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=e.message
        ) from e
    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=e.message
        ) from e


@router.delete("/{company_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_company(
    company_id: UUID,
    service: CompanyService = Depends(get_company_service),
):
    """Удалить компанию"""
    try:
        service.delete_company(company_id)
        return None
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=e.message
        ) from e


@router.get("", response_model=List[CompanyResponse])
async def get_all_companies(
    skip: int = 0,
    limit: int = 100,
    service: CompanyService = Depends(get_company_service),
):
    """Получить все компании"""
    companies = service.get_all_companies(skip=skip, limit=limit)
    return companies
