"""Pydantic схемы для отчетов"""

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.report import ReportStatus, ReportType


class ReportCreate(BaseModel):
    """Схема для создания отчета"""

    company_id: UUID = Field(
        ...,
        description="ID компании",
    )
    report_type: ReportType = Field(
        ...,
        description="Тип отчета",
    )
    name: Optional[str] = Field(
        None,
        max_length=255,
        description="Название отчета (генерируется автоматически если не указано)",
    )
    period_from: datetime = Field(
        ...,
        description="Начало периода",
    )
    period_to: datetime = Field(
        ...,
        description="Конец периода",
    )

    @field_validator("period_to")
    @classmethod
    def validate_period(cls, v: datetime, info) -> datetime:
        """Проверить что период корректный"""
        period_from = info.data.get("period_from")
        if period_from and v < period_from:
            raise ValueError("period_to must be greater than period_from")
        return v


class ReportResponse(BaseModel):
    """Схема ответа c метаданными отчета"""

    id: UUID
    company_id: UUID
    report_type: ReportType
    name: str
    period_from: datetime
    period_to: datetime
    status: ReportStatus
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class ReportDataResponse(BaseModel):
    """Схема ответа c данными отчета"""

    id: UUID
    report_type: ReportType
    name: str
    period_from: datetime
    period_to: datetime
    status: ReportStatus
    data: Optional[dict[str, Any]] = Field(
        None,
        description="Данные отчета",
    )

    model_config = ConfigDict(from_attributes=True)


class ReportListResponse(BaseModel):
    """Схема для списка отчетов"""

    items: list[ReportResponse]
    total: int
    skip: int
    limit: int
