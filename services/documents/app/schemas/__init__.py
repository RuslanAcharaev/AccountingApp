"""Pydantic схемы для документов"""

from app.schemas.document import (
    DocumentCreate,
    DocumentFilter,
    DocumentListResponse,
    DocumentResponse,
    DocumentUpdate,
)

__all__ = [
    "DocumentCreate",
    "DocumentUpdate",
    "DocumentResponse",
    "DocumentListResponse",
    "DocumentFilter",
]
