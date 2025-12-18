"""API endpoints для управления счетами"""

from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.schemas.accounting import AccountCreate, AccountResponse, AccountUpdate
from app.services.account_service import AccountService
from shared.clients.users_client import UsersClient
from shared.database.session import get_db
from shared.models.accounting import AccountType
from shared.utils.exceptions import NotFoundError, ValidationError

router = APIRouter(prefix="/api/v1/accounts", tags=["accounts"])


def get_users_client() -> UsersClient:
    """Dependency для получения UsersClient"""
    return UsersClient()


def get_account_service(
    db: Session = Depends(get_db), users_client: UsersClient = Depends(get_users_client)
) -> AccountService:
    """Dependency для получения AccountService"""
    return AccountService(db, users_client)


@router.post("", response_model=AccountResponse, status_code=status.HTTP_201_CREATED)
async def create_account(
    account_data: AccountCreate,
    service: AccountService = Depends(get_account_service),
):
    """Создать новый счет"""
    try:
        account = service.create_account(account_data)
        return account
    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=e.message
        ) from e


@router.get("/{account_id}", response_model=AccountResponse)
async def get_account(
    account_id: UUID,
    service: AccountService = Depends(get_account_service),
):
    """Получить счет по ID"""
    try:
        account = service.get_account(account_id)
        return account
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=e.message
        ) from e


@router.put("/{account_id}", response_model=AccountResponse)
async def update_account(
    account_id: UUID,
    account_data: AccountUpdate,
    service: AccountService = Depends(get_account_service),
):
    """Обновить счет"""
    try:
        account = service.update_account(account_id, account_data)
        return account
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=e.message
        ) from e
    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=e.message
        ) from e


@router.delete("/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_account(
    account_id: UUID,
    service: AccountService = Depends(get_account_service),
):
    """Удалить счет"""
    try:
        service.delete_account(account_id)
        return None
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=e.message
        ) from e


@router.get("/company/{company_id}/accounts", response_model=List[AccountResponse])
async def get_company_accounts(
    company_id: UUID,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    account_type: Optional[AccountType] = Query(None),
    service: AccountService = Depends(get_account_service),
):
    """Получить все счета компании"""
    accounts = service.get_company_accounts(
        company_id=company_id, skip=skip, limit=limit, account_type=account_type
    )
    return accounts


@router.get("/{account_id}/balance")
async def get_account_balance(
    account_id: UUID,
    recalculate: bool = Query(
        False, description="Пересчитать баланс на основе транзакций"
    ),
    service: AccountService = Depends(get_account_service),
):
    """Получить баланс счета"""
    try:
        if recalculate:
            result = service.recalculate_balance(account_id)
            return {
                "account_id": result["id"],
                "account_number": result["number"],
                "account_name": result["name"],
                "balance": float(result["balance"]),
                "recalculated": True,
            }
        else:
            balance = service.calculate_balance(account_id)
            account = service.get_account(account_id)
            return {
                "account_id": account_id,
                "account_number": account["number"],
                "account_name": account["name"],
                "balance": float(balance),
                "recalculated": False,
            }
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=e.message
        ) from e
