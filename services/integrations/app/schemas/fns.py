from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class SubmitDeclarationRequest(BaseModel):
    """Запрос на подачу декларации"""

    report_id: UUID = Field(..., description="ID отчёта")


class SubmitDeclarationResponse(BaseModel):
    """Ответ на подачу декларации"""

    submission_id: str
    status: str
    message: str
    report_id: UUID | None = None
    company_inn: str | None = None
    tax_amount: Decimal | None = None
    period: str | None = None


class CheckStatusResponse(BaseModel):
    """Ответ на проверку статуса"""

    submission_id: str
    status: str
    message: str
    errors: list[str] = []
    accepted_at: str | None = None


class ValidateINNRequest(BaseModel):
    """Запрос на проверку ИНН"""

    inn: str = Field(..., min_length=10, max_length=12)


class ValidateINNResponse(BaseModel):
    """Ответ на проверку ИНН"""

    found: bool
    inn: str
    name: str | None = None
    status: str | None = None
    error: str | None = None
