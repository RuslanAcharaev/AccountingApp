"""API endpoints для управления проводками"""

from datetime import date
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.schemas.accounting import TransactionCreate, TransactionResponse
from app.services.transaction_service import TransactionService
from shared.clients.users_client import UsersClient
from shared.database.session import get_db
from shared.utils.exceptions import NotFoundError, ValidationError

router = APIRouter(prefix="/api/v1/transactions", tags=["transactions"])


def get_users_client() -> UsersClient:
    """Dependency для получения UsersClient"""
    return UsersClient()


def get_transaction_service(
    db: Session = Depends(get_db), users_client: UsersClient = Depends(get_users_client)
) -> TransactionService:
    """Dependency для получения TransactionService"""
    return TransactionService(db, users_client)


@router.post(
    "", response_model=TransactionResponse, status_code=status.HTTP_201_CREATED
)
async def create_transaction(
    transaction_data: TransactionCreate,
    service: TransactionService = Depends(get_transaction_service),
):
    """Создать новую проводку"""
    try:
        transaction = service.create_transaction(transaction_data)
        return transaction
    except (NotFoundError, ValidationError) as e:
        status_code = (
            status.HTTP_404_NOT_FOUND
            if isinstance(e, NotFoundError)
            else status.HTTP_422_UNPROCESSABLE_ENTITY
        )
        raise HTTPException(status_code=status_code, detail=e.message) from e


@router.get("/{transaction_id}", response_model=TransactionResponse)
async def get_transaction(
    transaction_id: UUID,
    service: TransactionService = Depends(get_transaction_service),
):
    """Получить проводку по ID"""
    try:
        transaction = service.get_transaction(transaction_id)
        return transaction
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=e.message
        ) from e


@router.delete("/{transaction_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_transaction(
    transaction_id: UUID,
    service: TransactionService = Depends(get_transaction_service),
):
    """Удалить проводку (c откатом балансов)"""
    try:
        service.delete_transaction(transaction_id)
        return None
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=e.message
        ) from e


@router.get(
    "/company/{company_id}/transactions", response_model=List[TransactionResponse]
)
async def get_company_transactions(
    company_id: UUID,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    service: TransactionService = Depends(get_transaction_service),
):
    """Получить все проводки компании"""
    transactions = service.get_company_transactions(
        company_id=company_id,
        skip=skip,
        limit=limit,
        start_date=start_date,
        end_date=end_date,
    )
    return transactions


@router.get(
    "/account/{account_id}/transactions", response_model=List[TransactionResponse]
)
async def get_account_transactions(
    account_id: UUID,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    service: TransactionService = Depends(get_transaction_service),
):
    """Получить все проводки по счету"""
    transactions = service.get_account_transactions(
        account_id=account_id, skip=skip, limit=limit
    )
    return transactions
