"""API эндпоинты для отчетов"""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.models.report import ReportStatus, ReportType
from app.schemas.report import (
    ReportCreate,
    ReportDataResponse,
    ReportListResponse,
    ReportResponse,
)
from app.services.report_service import ReportService
from shared.database.session import get_db
from shared.utils.exceptions import NotFoundError, ValidationError

router = APIRouter(prefix="/api/v1/reports", tags=["reports"])


def get_report_service(db: Session = Depends(get_db)) -> ReportService:
    """Dependency для получения сервиса отчетов"""
    return ReportService(db)


# ==================== Информация ====================


@router.get(
    "/types",
    response_model=list[dict],
    summary="Список типов отчетов",
)
def get_report_types(
    service: ReportService = Depends(get_report_service),
):
    """Получить доступные типы отчетов"""
    return service.get_available_report_types()


@router.get(
    "/{report_id}/status",
    response_model=dict,
    summary="Статус генерации отчёта",
)
def get_report_status(
    report_id: UUID,
    service: ReportService = Depends(get_report_service),
):
    """
    Получить статус генерации отчёта.
    """
    try:
        return service.get_report_status(report_id)
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Report {report_id} not found",
        ) from e


@router.post(
    "/{report_id}/submit-to-fns",
    response_model=ReportResponse,
    summary="Отметить отправку в ФНС",
)
def mark_submitted_to_fns(
    report_id: UUID,
    submission_id: str = Query(..., description="ID заявки в ФНС"),
    service: ReportService = Depends(get_report_service),
):
    """
    Отметить что декларация отправлена в ФНС.

    Вызывается автоматически сервисом интеграций.
    """
    try:
        return service.submit_to_fns(report_id, submission_id)
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Report {report_id} not found",
        ) from e


# ==================== CREATE ====================


@router.post(
    "/",
    response_model=ReportResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Создать отчет",
)
def create_report(
    report_data: ReportCreate,
    service: ReportService = Depends(get_report_service),
):
    """Создать и сгенерировать отчет"""
    try:
        return service.create_report(report_data)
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
    "/{report_id}",
    response_model=ReportResponse,
    summary="Получить отчет",
)
def get_report(
    report_id: UUID,
    service: ReportService = Depends(get_report_service),
):
    """Получить информацию o6 отчете"""
    try:
        return service.get_report(report_id)
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Report {report_id} not found",
        ) from e


@router.get(
    "/{report_id}/data",
    response_model=ReportDataResponse,
    summary="Получить данные отчета",
)
def get_report_data(
    report_id: UUID,
    service: ReportService = Depends(get_report_service),
):
    """Получить данные отчета (JSON)"""
    try:
        return service.get_report_data(report_id)
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Report {report_id} not found",
        ) from e


@router.get(
    "/company/{company_id}",
    response_model=ReportListResponse,
    summary="Список отчетов компании",
)
def get_company_reports(
    company_id: UUID,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    report_type: Optional[ReportType] = Query(None),
    report_status: Optional[ReportStatus] = Query(None, alias="status"),
    service: ReportService = Depends(get_report_service),
):
    """Получить список отчетов компании"""
    reports, total = service.get_reports(
        company_id=company_id,
        skip=skip,
        limit=limit,
        report_type=report_type,
        status=report_status,
    )

    return ReportListResponse(
        items=reports,
        total=total,
        skip=skip,
        limit=limit,
    )


# ==================== DELETE ====================


@router.delete(
    "/{report_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить отчет",
)
def delete_report(
    report_id: UUID,
    service: ReportService = Depends(get_report_service),
):
    """Удалить отчет"""
    try:
        service.delete_report(report_id)
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Report {report_id} not found",
        ) from e
