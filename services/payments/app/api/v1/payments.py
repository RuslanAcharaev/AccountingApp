"""API эндпоинты для платежей"""

from datetime import date
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.models.payment import PaymentMethod, PaymentStatus, PaymentType
from app.schemas.payment import (
    PaymentCreate,
    PaymentListResponse,
    PaymentResponse,
    PaymentUpdate,
)
from app.services.payment_service import PaymentService
from shared.database.session import get_db
from shared.utils.exceptions import NotFoundError, ValidationError

router = APIRouter(prefix="/api/v1/payments", tags=["payments"])


def get_payment_service(db: Session = Depends(get_db)) -> PaymentService:
    """Dependency для получения сервиса платежей"""
    return PaymentService(db)


# ==================== CREATE ====================


@router.post(
    "/",
    response_model=PaymentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Создать платёж",
)
def create_payment(
    payment_data: PaymentCreate,
    auto_number: bool = Query(False, description="Автоматическая нумерация"),
    service: PaymentService = Depends(get_payment_service),
):
    """Создать новый платёж"""
    try:
        if auto_number:
            return service.create_payment_with_auto_number(payment_data)
        return service.create_payment(payment_data)
    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": str(e), "field": e.field},
        ) from e
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        ) from e


# ==================== READ ====================


@router.get(
    "/{payment_id}",
    response_model=PaymentResponse,
    summary="Получить платёж",
)
def get_payment(
    payment_id: UUID,
    service: PaymentService = Depends(get_payment_service),
):
    """Получить платёж по ID"""
    try:
        return service.get_payment(payment_id)
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Payment {payment_id} not found",
        ) from e


@router.get(
    "/company/{company_id}",
    response_model=PaymentListResponse,
    summary="Список платежей компании",
)
def get_company_payments(
    company_id: UUID,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    payment_type: Optional[PaymentType] = Query(None),
    payment_status: Optional[PaymentStatus] = Query(None, alias="status"),
    payment_method: Optional[PaymentMethod] = Query(None),
    counterparty_id: Optional[UUID] = Query(None),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    service: PaymentService = Depends(get_payment_service),
):
    """Получить список платежей компании"""
    payments, total = service.get_payments(
        company_id=company_id,
        skip=skip,
        limit=limit,
        payment_type=payment_type,
        status=payment_status,
        payment_method=payment_method,
        counterparty_id=counterparty_id,
        date_from=date_from,
        date_to=date_to,
    )

    return PaymentListResponse(
        items=payments,
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/company/{company_id}/totals",
    response_model=dict,
    summary="Итоги по платежам",
)
def get_payment_totals(
    company_id: UUID,
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    service: PaymentService = Depends(get_payment_service),
):
    """Получить итоги по платежам (входящие, исходящие, баланс)"""
    return service.get_totals(
        company_id=company_id,
        date_from=date_from,
        date_to=date_to,
    )


@router.get(
    "/company/{company_id}/next-number",
    response_model=dict,
    summary="Следующий номер платежа",
)
def get_next_payment_number(
    company_id: UUID,
    payment_type: PaymentType,
    service: PaymentService = Depends(get_payment_service),
):
    """Получить следующий номер платежа"""
    next_number = service.get_next_payment_number(company_id, payment_type)
    return {"next_number": next_number}


# ==================== UPDATE ====================


@router.put(
    "/{payment_id}",
    response_model=PaymentResponse,
    summary="Обновить платёж",
)
def update_payment(
    payment_id: UUID,
    update_data: PaymentUpdate,
    service: PaymentService = Depends(get_payment_service),
):
    """Обновить платёж"""
    try:
        return service.update_payment(payment_id, update_data)
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Payment {payment_id} not found",
        ) from e
    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": str(e), "field": e.field},
        ) from e


@router.patch(
    "/{payment_id}/status",
    response_model=PaymentResponse,
    summary="Изменить статус платежа",
)
def change_payment_status(
    payment_id: UUID,
    new_status: PaymentStatus,
    service: PaymentService = Depends(get_payment_service),
):
    """Изменить статус платежа"""
    try:
        return service.change_status(payment_id, new_status)
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Payment {payment_id} not found",
        ) from e
    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": str(e), "field": e.field},
        ) from e


@router.post(
    "/{payment_id}/complete",
    response_model=PaymentResponse,
    summary="Провести платёж",
)
def complete_payment(
    payment_id: UUID,
    service: PaymentService = Depends(get_payment_service),
):
    """Провести платёж"""
    try:
        return service.complete_payment(payment_id)
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Payment {payment_id} not found",
        ) from e
    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": str(e), "field": e.field},
        ) from e


@router.post(
    "/{payment_id}/cancel",
    response_model=PaymentResponse,
    summary="Отменить платёж",
)
def cancel_payment(
    payment_id: UUID,
    service: PaymentService = Depends(get_payment_service),
):
    """Отменить платёж"""
    try:
        return service.cancel_payment(payment_id)
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Payment {payment_id} not found",
        ) from e
    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": str(e), "field": e.field},
        ) from e


# ==================== DELETE ====================


@router.delete(
    "/{payment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить платёж",
)
def delete_payment(
    payment_id: UUID,
    service: PaymentService = Depends(get_payment_service),
):
    """Удалить платёж (только не проведённые)"""
    try:
        service.delete_payment(payment_id)
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Payment {payment_id} not found",
        ) from e
    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": str(e), "field": e.field},
        ) from e
