"""
Тесты сервисного слоя payments.
"""

from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from app.models.payment import PaymentMethod, PaymentStatus, PaymentType
from app.schemas.payment import PaymentCreate, PaymentUpdate
from app.services.payment_service import PaymentService

from shared.utils.exceptions import NotFoundError, ValidationError


class TestPaymentServiceCreate:
    """Тесты создания платежа"""

    def test_create_payment_success(self, mock_db_session, mock_users_client):
        """Успешное создание платежа"""
        service = PaymentService(mock_db_session, mock_users_client)

        company_id = uuid4()
        data = PaymentCreate(
            company_id=company_id,
            payment_type=PaymentType.INCOMING,
            payment_number="PAY-2024-0001",
            payment_date=date.today(),
            amount=Decimal("50000.00"),
            description="Оплата по счёту",
        )

        mock_payment = MagicMock()
        mock_payment.id = uuid4()
        mock_payment.company_id = company_id
        mock_payment.payment_type = PaymentType.INCOMING
        mock_payment.payment_number = "PAY-2024-0001"
        mock_payment.payment_date = date.today()
        mock_payment.amount = Decimal("50000.00")
        mock_payment.currency = "RUB"
        mock_payment.payment_method = PaymentMethod.BANK_TRANSFER
        mock_payment.counterparty_id = None
        mock_payment.counterparty_name = None
        mock_payment.bank_account = None
        mock_payment.bank_name = None
        mock_payment.description = "Оплата по счёту"
        mock_payment.document_id = None
        mock_payment.transaction_id = None
        mock_payment.status = PaymentStatus.PENDING
        mock_payment.error_message = None
        mock_payment.created_at = "2024-01-01T00:00:00"
        mock_payment.updated_at = None
        mock_payment.completed_at = None

        with patch.object(service.repository, "get_by_number", return_value=None):
            with patch.object(service.repository, "create", return_value=mock_payment):
                with patch(
                    "app.services.payment_service.send_event", return_value=True
                ):
                    result = service.create_payment(data)

        assert result.payment_number == "PAY-2024-0001"
        assert result.amount == Decimal("50000.00")
        mock_users_client.validate_company.assert_called_once_with(company_id)

    def test_create_payment_duplicate_number_fails(
        self, mock_db_session, mock_users_client
    ):
        """Дублирующийся номер — ошибка"""
        service = PaymentService(mock_db_session, mock_users_client)

        data = PaymentCreate(
            company_id=uuid4(),
            payment_type=PaymentType.INCOMING,
            payment_number="PAY-EXISTING",
            payment_date=date.today(),
            amount=Decimal("1000.00"),
        )

        existing = MagicMock()
        existing.payment_number = "PAY-EXISTING"

        with patch.object(service.repository, "get_by_number", return_value=existing):
            with pytest.raises(ValidationError) as exc_info:
                service.create_payment(data)

        assert "already exists" in str(exc_info.value).lower()

    def test_create_payment_invalid_company_fails(
        self, mock_db_session, mock_users_client
    ):
        """Несуществующая компания — ошибка"""
        mock_users_client.validate_company.side_effect = NotFoundError("Company", "xxx")

        service = PaymentService(mock_db_session, mock_users_client)

        data = PaymentCreate(
            company_id=uuid4(),
            payment_type=PaymentType.INCOMING,
            payment_number="PAY-001",
            payment_date=date.today(),
            amount=Decimal("1000.00"),
        )

        with pytest.raises(NotFoundError):
            service.create_payment(data)


class TestPaymentServiceUpdate:
    """Тесты обновления платежа"""

    def test_update_payment_success(self, mock_db_session, mock_users_client):
        """Успешное обновление"""
        service = PaymentService(mock_db_session, mock_users_client)

        payment_id = uuid4()

        mock_payment = MagicMock()
        mock_payment.id = payment_id
        mock_payment.company_id = uuid4()
        mock_payment.payment_type = PaymentType.INCOMING
        mock_payment.payment_number = "PAY-001"
        mock_payment.status = PaymentStatus.PENDING
        mock_payment.is_editable = True

        updated_payment = MagicMock()
        updated_payment.id = payment_id
        updated_payment.company_id = mock_payment.company_id
        updated_payment.payment_type = PaymentType.INCOMING
        updated_payment.payment_number = "PAY-001"
        updated_payment.payment_date = date.today()
        updated_payment.amount = Decimal("75000.00")
        updated_payment.currency = "RUB"
        updated_payment.payment_method = PaymentMethod.BANK_TRANSFER
        updated_payment.counterparty_id = None
        updated_payment.counterparty_name = None
        updated_payment.bank_account = None
        updated_payment.bank_name = None
        updated_payment.description = None
        updated_payment.document_id = None
        updated_payment.transaction_id = None
        updated_payment.status = PaymentStatus.PENDING
        updated_payment.error_message = None
        updated_payment.created_at = "2024-01-01"
        updated_payment.updated_at = "2024-01-02"
        updated_payment.completed_at = None

        data = PaymentUpdate(amount=Decimal("75000.00"))

        with patch.object(service.repository, "get_by_id", return_value=mock_payment):
            with patch.object(
                service.repository, "update", return_value=updated_payment
            ):
                result = service.update_payment(payment_id, data)

        assert result.amount == Decimal("75000.00")

    def test_update_completed_payment_fails(self, mock_db_session, mock_users_client):
        """Обновление проведённого платежа — ошибка"""
        service = PaymentService(mock_db_session, mock_users_client)

        mock_payment = MagicMock()
        mock_payment.id = uuid4()
        mock_payment.status = PaymentStatus.COMPLETED
        mock_payment.is_editable = False

        data = PaymentUpdate(amount=Decimal("75000.00"))

        with patch.object(service.repository, "get_by_id", return_value=mock_payment):
            with pytest.raises(ValidationError) as exc_info:
                service.update_payment(mock_payment.id, data)

        assert "cannot be edited" in str(exc_info.value).lower()


class TestPaymentStatusTransitions:
    """Тесты переходов статусов"""

    @pytest.mark.parametrize(
        "from_status,to_status,allowed",
        [
            # Из PENDING
            (PaymentStatus.PENDING, PaymentStatus.PROCESSING, True),
            (PaymentStatus.PENDING, PaymentStatus.COMPLETED, True),
            (PaymentStatus.PENDING, PaymentStatus.FAILED, True),
            (PaymentStatus.PENDING, PaymentStatus.CANCELLED, True),
            # Из PROCESSING
            (PaymentStatus.PROCESSING, PaymentStatus.COMPLETED, True),
            (PaymentStatus.PROCESSING, PaymentStatus.FAILED, True),
            (PaymentStatus.PROCESSING, PaymentStatus.CANCELLED, True),
            (PaymentStatus.PROCESSING, PaymentStatus.PENDING, False),
            # Из COMPLETED — никуда
            (PaymentStatus.COMPLETED, PaymentStatus.PENDING, False),
            (PaymentStatus.COMPLETED, PaymentStatus.CANCELLED, False),
            # Из FAILED
            (PaymentStatus.FAILED, PaymentStatus.PENDING, True),  # Повторная попытка
            (PaymentStatus.FAILED, PaymentStatus.CANCELLED, True),
            (PaymentStatus.FAILED, PaymentStatus.COMPLETED, False),
            # Из CANCELLED — никуда
            (PaymentStatus.CANCELLED, PaymentStatus.PENDING, False),
            (PaymentStatus.CANCELLED, PaymentStatus.COMPLETED, False),
        ],
    )
    def test_status_transition(
        self,
        mock_db_session,
        mock_users_client,
        from_status,
        to_status,
        allowed,
    ):
        """Проверка допустимости переходов статусов"""
        service = PaymentService(mock_db_session, mock_users_client)

        payment_id = uuid4()

        mock_payment = MagicMock()
        mock_payment.id = payment_id
        mock_payment.status = from_status

        with patch.object(service.repository, "get_by_id", return_value=mock_payment):
            if allowed:
                updated = MagicMock()
                updated.id = payment_id
                updated.company_id = uuid4()
                updated.payment_type = PaymentType.INCOMING
                updated.payment_number = "PAY-001"
                updated.payment_date = date.today()
                updated.amount = Decimal("1000.00")
                updated.currency = "RUB"
                updated.payment_method = PaymentMethod.BANK_TRANSFER
                updated.counterparty_id = None
                updated.counterparty_name = None
                updated.bank_account = None
                updated.bank_name = None
                updated.description = None
                updated.document_id = None
                updated.transaction_id = None
                updated.status = to_status
                updated.error_message = None
                updated.created_at = "2024-01-01"
                updated.updated_at = "2024-01-02"
                updated.completed_at = (
                    "2024-01-02" if to_status == PaymentStatus.COMPLETED else None
                )

                with patch.object(
                    service.repository, "update_status", return_value=updated
                ):
                    with patch(
                        "app.services.payment_service.send_event", return_value=True
                    ):
                        result = service.change_status(payment_id, to_status)
                        assert result.status == to_status
            else:
                with pytest.raises(ValidationError) as exc_info:
                    service.change_status(payment_id, to_status)

                assert "cannot change status" in str(exc_info.value).lower()


class TestPaymentServiceComplete:
    """Тесты проведения платежа"""

    def test_complete_payment_publishes_event(self, mock_db_session, mock_users_client):
        """При проведении публикуется событие"""
        service = PaymentService(mock_db_session, mock_users_client)

        payment_id = uuid4()

        mock_payment = MagicMock()
        mock_payment.id = payment_id
        mock_payment.status = PaymentStatus.PENDING

        completed_payment = MagicMock()
        completed_payment.id = payment_id
        completed_payment.company_id = uuid4()
        completed_payment.payment_type = PaymentType.INCOMING
        completed_payment.payment_number = "PAY-001"
        completed_payment.payment_date = date.today()
        completed_payment.amount = Decimal("1000.00")
        completed_payment.currency = "RUB"
        completed_payment.payment_method = PaymentMethod.BANK_TRANSFER
        completed_payment.counterparty_id = None
        completed_payment.counterparty_name = None
        completed_payment.bank_account = None
        completed_payment.bank_name = None
        completed_payment.description = None
        completed_payment.document_id = None
        completed_payment.transaction_id = None
        completed_payment.status = PaymentStatus.COMPLETED
        completed_payment.error_message = None
        completed_payment.created_at = "2024-01-01"
        completed_payment.updated_at = "2024-01-02"
        completed_payment.completed_at = "2024-01-02"

        with patch.object(service.repository, "get_by_id", return_value=mock_payment):
            with patch.object(
                service.repository, "update_status", return_value=completed_payment
            ):
                with patch(
                    "app.services.payment_service.send_event", return_value=True
                ) as mock_send:
                    result = service.complete_payment(payment_id)

        assert result.status == PaymentStatus.COMPLETED
        # Проверяем, что событие было отправлено
        mock_send.assert_called()


class TestPaymentServiceDelete:
    """Тесты удаления платежа"""

    def test_delete_pending_success(self, mock_db_session, mock_users_client):
        """Удаление ожидающего платежа"""
        service = PaymentService(mock_db_session, mock_users_client)

        payment_id = uuid4()

        mock_payment = MagicMock()
        mock_payment.id = payment_id
        mock_payment.status = PaymentStatus.PENDING
        mock_payment.is_completed = False

        with patch.object(service.repository, "get_by_id", return_value=mock_payment):
            with patch.object(service.repository, "delete", return_value=True):
                result = service.delete_payment(payment_id)

        assert result is True

    def test_delete_completed_fails(self, mock_db_session, mock_users_client):
        """Удаление проведённого — ошибка"""
        service = PaymentService(mock_db_session, mock_users_client)

        payment_id = uuid4()

        mock_payment = MagicMock()
        mock_payment.id = payment_id
        mock_payment.status = PaymentStatus.COMPLETED
        mock_payment.is_completed = True

        with patch.object(service.repository, "get_by_id", return_value=mock_payment):
            with pytest.raises(ValidationError) as exc_info:
                service.delete_payment(payment_id)

        assert "cannot be deleted" in str(exc_info.value).lower()


class TestPaymentServiceTotals:
    """Тесты расчёта итогов"""

    def test_get_totals(self, db_session, sample_company_id, mock_users_client):
        """Расчёт итогов по платежам"""
        from app.repositories.payment_repository import PaymentRepository

        repo = PaymentRepository(db_session)

        # Входящие
        for i, amount in enumerate([10000, 20000]):
            repo.create(
                company_id=sample_company_id,
                payment_type=PaymentType.INCOMING,
                payment_number=f"PAY-IN-{i}",
                payment_date=date.today(),
                amount=Decimal(str(amount)),
                status=PaymentStatus.COMPLETED,
            )

        # Исходящие
        repo.create(
            company_id=sample_company_id,
            payment_type=PaymentType.OUTGOING,
            payment_number="PAY-OUT-0",
            payment_date=date.today(),
            amount=Decimal("5000.00"),
            status=PaymentStatus.COMPLETED,
        )

        service = PaymentService(db_session, mock_users_client)
        totals = service.get_totals(sample_company_id)

        assert totals["incoming"] == "30000.00"  # 10000 + 20000
        assert totals["outgoing"] == "5000.00"
        assert totals["balance"] == "25000.00"  # 30000 - 5000


class TestPaymentServiceAutoNumber:
    """Тесты автонумерации"""

    def test_get_next_payment_number(self, mock_db_session, mock_users_client):
        """Получение следующего номера"""
        service = PaymentService(mock_db_session, mock_users_client)

        company_id = uuid4()

        with patch.object(
            service.repository, "get_next_number", return_value="PAY-IN-2024-0001"
        ):
            number = service.get_next_payment_number(company_id, PaymentType.INCOMING)

        assert number == "PAY-IN-2024-0001"
