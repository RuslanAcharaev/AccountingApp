"""API эндпоинты для документов"""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.models.document import DocumentStatus, DocumentType
from app.schemas.document import (
    DocumentCreate,
    DocumentFilter,
    DocumentListResponse,
    DocumentResponse,
    DocumentUpdate,
)
from app.services.document_service import DocumentService
from shared.database.session import get_db
from shared.utils.exceptions import NotFoundError, ValidationError

router = APIRouter(prefix="/api/v1/documents", tags=["documents"])


def get_document_service(db: Session = Depends(get_db)) -> DocumentService:
    """Dependency для получения сервиса документов"""
    return DocumentService(db)


# ==================== CREATE ====================


@router.post(
    "/",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Создать документ",
    description="Создать новый документ. Если номер не указан, будет сгенерирован автоматически.",
)
def create_document(
    document_data: DocumentCreate,
    auto_number: bool = Query(False, description="Автоматическая нумерация"),
    service: DocumentService = Depends(get_document_service),
):
    """Создать новый документ"""
    try:
        if auto_number:
            return service.create_document_with_auto_number(document_data)
        return service.create_document(document_data)
    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": str(e), "field": e.field},
        ) from e


# ==================== READ ====================


@router.get(
    "/{document_id}",
    response_model=DocumentResponse,
    summary="Получить документ",
)
def get_document(
    document_id: UUID,
    service: DocumentService = Depends(get_document_service),
):
    """Получить документ по ID"""
    try:
        return service.get_document(document_id)
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document {document_id} not found",
        ) from e


@router.get(
    "/company/{company_id}",
    response_model=DocumentListResponse,
    summary="Список документов компании",
)
def get_company_documents(
    company_id: UUID,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    document_type: Optional[DocumentType] = Query(None),
    status: Optional[DocumentStatus] = Query(None),
    counterparty_id: Optional[UUID] = Query(None),
    is_incoming: Optional[bool] = Query(None),
    service: DocumentService = Depends(get_document_service),
):
    """Получить список документов компании c фильтрацией"""
    filters = DocumentFilter(
        document_type=document_type,
        status=status,
        counterparty_id=counterparty_id,
        is_incoming=is_incoming,
    )

    documents, total = service.get_documents(
        company_id=company_id,
        skip=skip,
        limit=limit,
        filters=filters,
    )

    return DocumentListResponse(
        items=documents,
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/company/{company_id}/next-number",
    response_model=dict,
    summary="Получить следующий номер документа",
)
def get_next_document_number(
    company_id: UUID,
    document_type: DocumentType,
    service: DocumentService = Depends(get_document_service),
):
    """Получить следующий номер документа для предпросмотра"""
    next_number = service.get_next_document_number(company_id, document_type)
    return {"next_number": next_number}


# ==================== UPDATE ====================


@router.put(
    "/{document_id}",
    response_model=DocumentResponse,
    summary="Обновить документ",
)
def update_document(
    document_id: UUID,
    update_data: DocumentUpdate,
    service: DocumentService = Depends(get_document_service),
):
    """Обновить документ"""
    try:
        return service.update_document(document_id, update_data)
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document {document_id} not found",
        ) from e
    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": str(e), "field": e.field},
        ) from e


@router.patch(
    "/{document_id}/status",
    response_model=DocumentResponse,
    summary="Изменить статус документа",
)
def change_document_status(
    document_id: UUID,
    new_status: DocumentStatus,
    service: DocumentService = Depends(get_document_service),
):
    """Изменить статус документа"""
    try:
        return service.change_status(document_id, new_status)
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document {document_id} not found",
        ) from e
    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": str(e), "field": e.field},
        ) from e


@router.post(
    "/{document_id}/approve",
    response_model=DocumentResponse,
    summary="Утвердить документ",
)
def approve_document(
    document_id: UUID,
    service: DocumentService = Depends(get_document_service),
):
    """Утвердить документ"""
    try:
        return service.approve_document(document_id)
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document {document_id} not found",
        ) from e
    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": str(e), "field": e.field},
        ) from e


@router.post(
    "/{document_id}/cancel",
    response_model=DocumentResponse,
    summary="Отменить документ",
)
def cancel_document(
    document_id: UUID,
    service: DocumentService = Depends(get_document_service),
):
    """Отменить документ"""
    try:
        return service.cancel_document(document_id)
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document {document_id} not found",
        ) from e
    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": str(e), "field": e.field},
        ) from e


# ==================== DELETE ====================


@router.delete(
    "/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить документ",
)
def delete_document(
    document_id: UUID,
    service: DocumentService = Depends(get_document_service),
):
    """Удалить документ (только черновики)"""
    try:
        service.delete_document(document_id)
    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document {document_id} not found",
        ) from e
    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": str(e), "field": e.field},
        ) from e
