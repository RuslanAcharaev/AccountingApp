"""Сервис для работы c документами"""

from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.document import DocumentStatus, DocumentType
from app.repositories.document_repository import DocumentRepository
from app.schemas.document import (
    DocumentCreate,
    DocumentFilter,
    DocumentResponse,
    DocumentUpdate,
)
from shared.clients.users_client import UsersClient
from shared.utils.exceptions import NotFoundError, ValidationError
from shared.utils.logger import get_logger

logger = get_logger(__name__)


# Префиксы для автонумерации документов
DOCUMENT_PREFIXES = {
    DocumentType.INVOICE: "INV",
    DocumentType.BILL: "BILL",
    DocumentType.ACT: "ACT",
    DocumentType.WAYBILL: "WB",
    DocumentType.PAYMENT_ORDER: "PAY",
    DocumentType.CONTRACT: "CTR",
    DocumentType.RECEIPT: "RCP",
    DocumentType.CREDIT_NOTE: "CN",
    DocumentType.DEBIT_NOTE: "DN",
    DocumentType.OTHER: "DOC",
}


class DocumentService:
    """Сервис для бизнес-логики работы c документами"""

    def __init__(
        self,
        db: Session,
        users_client: UsersClient | None = None,
    ):
        self.repository = DocumentRepository(db)
        self.users_client = users_client or UsersClient()

    def create_document(self, data: DocumentCreate) -> DocumentResponse:
        """
        Создать новый документ.

        Args:
            data: Данные для создания документа

        Returns:
            Созданный документ

        Raises:
            CompanyNotFoundException: Компания не найдена
            ValidationError: Документ c таким номером уже существует
        """
        # Валидируем существование компании через HTTP клиент
        try:
            self.users_client.validate_company(data.company_id)
        except Exception as e:
            # Если это уже ValidationError или NotFoundError, пробрасываем дальше
            if isinstance(e, (ValidationError, NotFoundError)):
                raise
            # Иначе оборачиваем в ValidationError
            raise ValidationError(
                f"Failed to validate company: {e!s}",
                field="company_id",
            ) from e

        # Проверяем уникальность номера
        existing = self.repository.get_by_number(
            company_id=data.company_id,
            document_type=data.document_type,
            document_number=data.document_number,
        )
        if existing:
            raise ValidationError(
                f"Document {data.document_type.value} with number "
                f"'{data.document_number}' already exists",
                field="document_number",
            )

        # Создаём документ
        document = self.repository.create(**data.model_dump())

        logger.info(
            f"Created document {document.id}: "
            f"{document.document_type.value} #{document.document_number}"
        )

        return DocumentResponse.model_validate(document)

    def create_document_with_auto_number(
        self,
        data: DocumentCreate,
    ) -> DocumentResponse:
        """
        Создать документ c автоматической нумерацией.

        Если document_number пустой, генерирует номер автоматически.
        """
        # Валидируем существование компании через HTTP клиент
        try:
            self.users_client.validate_company(data.company_id)
        except Exception as e:
            # Если это уже ValidationError или NotFoundError, пробрасываем дальше
            if isinstance(e, (ValidationError, NotFoundError)):
                raise
            # Иначе оборачиваем в ValidationError
            raise ValidationError(
                f"Failed to validate company: {e!s}",
                field="company_id",
            ) from e

        # Генерируем номер если не указан
        if not data.document_number:
            prefix = DOCUMENT_PREFIXES.get(data.document_type, "DOC")
            data.document_number = self.repository.get_next_number(
                company_id=data.company_id,
                document_type=data.document_type,
                prefix=prefix,
            )

        return self.create_document(data)

    def get_document(self, document_id: UUID) -> DocumentResponse:
        """Получить документ по ID"""
        document = self.repository.get_by_id(document_id)
        if not document:
            raise NotFoundError("Document", str(document_id))

        return DocumentResponse.model_validate(document)

    def get_documents(
        self,
        company_id: UUID,
        skip: int = 0,
        limit: int = 100,
        filters: Optional[DocumentFilter] = None,
    ) -> tuple[list[DocumentResponse], int]:
        """
        Получить список документов компании.

        Returns:
            Кортеж (список документов, общее количество)
        """
        filter_kwargs = {}
        if filters:
            filter_kwargs = filters.model_dump(exclude_none=True)

        documents, total = self.repository.get_list(
            company_id=company_id,
            skip=skip,
            limit=limit,
            **filter_kwargs,
        )

        return (
            [DocumentResponse.model_validate(doc) for doc in documents],
            total,
        )

    def update_document(
        self,
        document_id: UUID,
        data: DocumentUpdate,
    ) -> DocumentResponse:
        """
        Обновить документ.

        Raises:
            NotFoundError: Документ не найден
            ValidationError: Документ нельзя редактировать
        """
        document = self.repository.get_by_id(document_id)
        if not document:
            raise NotFoundError("Document", str(document_id))

        # Проверяем возможность редактирования
        if not document.is_editable:
            raise ValidationError(
                f"Document in status '{document.status.value}' cannot be edited",
                field="status",
            )

        # Если меняется номер, проверяем уникальность
        new_number = data.document_number
        if new_number and new_number != document.document_number:
            existing = self.repository.get_by_number(
                company_id=document.company_id,
                document_type=document.document_type,
                document_number=new_number,
            )
            if existing:
                raise ValidationError(
                    f"Document with number '{new_number}' already exists",
                    field="document_number",
                )

        # Обновляем
        updated = self.repository.update(
            document_id,
            **data.model_dump(exclude_unset=True),
        )

        logger.info(f"Updated document {document_id}")
        return DocumentResponse.model_validate(updated)

    def change_status(
        self,
        document_id: UUID,
        new_status: DocumentStatus,
    ) -> DocumentResponse:
        """
        Изменить статус документа.

        Проверяет допустимость перехода между статусами.
        """
        document = self.repository.get_by_id(document_id)
        if not document:
            raise NotFoundError("Document", str(document_id))

        # Правила переходов статусов
        allowed_transitions = {
            DocumentStatus.DRAFT: [
                DocumentStatus.PENDING,
                DocumentStatus.APPROVED,
                DocumentStatus.CANCELLED,
            ],
            DocumentStatus.PENDING: [
                DocumentStatus.APPROVED,
                DocumentStatus.DRAFT,
                DocumentStatus.CANCELLED,
            ],
            DocumentStatus.APPROVED: [
                DocumentStatus.POSTED,
                DocumentStatus.CANCELLED,
            ],
            DocumentStatus.POSTED: [
                DocumentStatus.CANCELLED,
                DocumentStatus.ARCHIVED,
            ],
            DocumentStatus.CANCELLED: [
                DocumentStatus.ARCHIVED,
            ],
            DocumentStatus.ARCHIVED: [],  # Финальный статус
        }

        current_status = document.status
        if new_status not in allowed_transitions.get(current_status, []):
            raise ValidationError(
                f"Cannot change status from '{current_status.value}' "
                f"to '{new_status.value}'",
                field="status",
            )

        updated = self.repository.update_status(document_id, new_status)
        logger.info(
            f"Document {document_id} status changed: "
            f"{current_status.value} -> {new_status.value}"
        )

        return DocumentResponse.model_validate(updated)

    def approve_document(self, document_id: UUID) -> DocumentResponse:
        """Утвердить документ"""
        return self.change_status(document_id, DocumentStatus.APPROVED)

    def cancel_document(self, document_id: UUID) -> DocumentResponse:
        """Отменить документ"""
        return self.change_status(document_id, DocumentStatus.CANCELLED)

    def delete_document(self, document_id: UUID) -> bool:
        """
        Удалить документ.

        Raises:
            NotFoundError: Документ не найден
            ValidationError: Проведённый документ нельзя удалить
        """
        document = self.repository.get_by_id(document_id)
        if not document:
            raise NotFoundError("Document", str(document_id))

        if document.is_posted:
            raise ValidationError(
                "Posted document cannot be deleted. Cancel it first.",
                field="status",
            )

        result = self.repository.delete(document_id)
        logger.info(f"Deleted document {document_id}")
        return result

    def get_next_document_number(
        self,
        company_id: UUID,
        document_type: DocumentType,
    ) -> str:
        """Получить следующий номер документа для предпросмотра"""
        prefix = DOCUMENT_PREFIXES.get(document_type, "DOC")
        return self.repository.get_next_number(
            company_id=company_id,
            document_type=document_type,
            prefix=prefix,
        )
