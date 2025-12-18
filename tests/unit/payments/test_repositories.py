"""
Тесты репозитория payments сервиса.
"""

from datetime import date, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from app.models.payment import PaymentMethod, PaymentStatus, PaymentType
from app.repositories.payment_repository import PaymentRepository

from shared.utils.exceptions import NotFoundError


class TestPaymentRepositoryCreate:
    """Тесты создания платежа"""

    def test_create_incoming_payment(self, db_session, sample_incoming_payment_data):
        """Создание входящего платежа"""
        repo = PaymentRepository(db_session)

        payment = repo.create(**sample_incoming_payment_data)

        assert payment.id is not None
        assert payment.payment_type == PaymentType.INCOMING
        assert payment.payment_number == sample_incoming_payment_data["payment_number"]
        assert payment.amount == sample_incoming_payment_data["amount"]
        assert payment.status == PaymentStatus.PENDING

    def test_create_outgoing_payment(self, db_session, sample_outgoing_payment_data):
        """Создание исходящего платежа"""
        repo = PaymentRepository(db_session)

        payment = repo.create(**sample_outgoing_payment_data)

        assert payment.payment_type == PaymentType.OUTGOING
        assert payment.counterparty_name == "OOO Поставщик"
        assert payment.bank_account == "40702810400000012345"


class TestPaymentRepositoryGet:
    """Тесты получения платежей"""

    def test_get_by_id(self, db_session, sample_incoming_payment_data):
        """Получение платежа по ID"""
        repo = PaymentRepository(db_session)

        created = repo.create(**sample_incoming_payment_data)
        found = repo.get_by_id(created.id)

        assert found is not None
        assert found.id == created.id

    def test_get_by_id_not_found(self, db_session):
        """Несуществующий платёж — None"""
        repo = PaymentRepository(db_session)

        result = repo.get_by_id(uuid4())

        assert result is None

    def test_get_by_number(self, db_session, sample_incoming_payment_data):
        """Получение платежа по номеру"""
        repo = PaymentRepository(db_session)

        created = repo.create(**sample_incoming_payment_data)
        found = repo.get_by_number(
            company_id=sample_incoming_payment_data["company_id"],
            payment_number=sample_incoming_payment_data["payment_number"],
        )

        assert found is not None
        assert found.id == created.id

    def test_get_by_document(self, db_session, sample_incoming_payment_data):
        """Получение платежей по документу"""
        repo = PaymentRepository(db_session)

        document_id = uuid4()
        sample_incoming_payment_data["document_id"] = document_id
        repo.create(**sample_incoming_payment_data)

        payments = repo.get_by_document(document_id)

        assert len(payments) == 1
        assert payments[0].document_id == document_id


class TestPaymentRepositoryList:
    """Тесты списка платежей"""

    def test_get_list_basic(self, db_session, sample_company_id):
        """Получение списка платежей"""
        repo = PaymentRepository(db_session)

        for i in range(5):
            repo.create(
                company_id=sample_company_id,
                payment_type=PaymentType.INCOMING,
                payment_number=f"PAY-{i:04d}",
                payment_date=date.today(),
                amount=Decimal("1000.00"),
                status=PaymentStatus.PENDING,
            )

        payments, total = repo.get_list(sample_company_id)

        assert len(payments) == 5
        assert total == 5

    def test_get_list_filter_by_type(self, db_session, sample_company_id):
        """Фильтр по типу платежа"""
        repo = PaymentRepository(db_session)

        # Входящие
        for i in range(3):
            repo.create(
                company_id=sample_company_id,
                payment_type=PaymentType.INCOMING,
                payment_number=f"PAY-IN-{i:04d}",
                payment_date=date.today(),
                amount=Decimal("1000.00"),
                status=PaymentStatus.PENDING,
            )

        # Исходящие
        for i in range(2):
            repo.create(
                company_id=sample_company_id,
                payment_type=PaymentType.OUTGOING,
                payment_number=f"PAY-OUT-{i:04d}",
                payment_date=date.today(),
                amount=Decimal("500.00"),
                status=PaymentStatus.PENDING,
            )

        incoming, total = repo.get_list(
            sample_company_id,
            payment_type=PaymentType.INCOMING,
        )

        assert len(incoming) == 3
        assert total == 3

    def test_get_list_filter_by_status(self, db_session, sample_company_id):
        """Фильтр по статусу"""
        repo = PaymentRepository(db_session)

        # PENDING
        repo.create(
            company_id=sample_company_id,
            payment_type=PaymentType.INCOMING,
            payment_number="PAY-PENDING",
            payment_date=date.today(),
            amount=Decimal("1000.00"),
            status=PaymentStatus.PENDING,
        )

        # COMPLETED
        repo.create(
            company_id=sample_company_id,
            payment_type=PaymentType.INCOMING,
            payment_number="PAY-COMPLETED-1",
            payment_date=date.today(),
            amount=Decimal("2000.00"),
            status=PaymentStatus.COMPLETED,
        )
        repo.create(
            company_id=sample_company_id,
            payment_type=PaymentType.INCOMING,
            payment_number="PAY-COMPLETED-2",
            payment_date=date.today(),
            amount=Decimal("3000.00"),
            status=PaymentStatus.COMPLETED,
        )

        completed, total = repo.get_list(
            sample_company_id,
            status=PaymentStatus.COMPLETED,
        )

        assert len(completed) == 2
        assert total == 2

    def test_get_list_filter_by_method(self, db_session, sample_company_id):
        """Фильтр по способу оплаты"""
        repo = PaymentRepository(db_session)

        # Bank transfer
        repo.create(
            company_id=sample_company_id,
            payment_type=PaymentType.INCOMING,
            payment_number="PAY-BANK",
            payment_date=date.today(),
            amount=Decimal("1000.00"),
            payment_method=PaymentMethod.BANK_TRANSFER,
            status=PaymentStatus.PENDING,
        )

        # Cash
        repo.create(
            company_id=sample_company_id,
            payment_type=PaymentType.INCOMING,
            payment_number="PAY-CASH",
            payment_date=date.today(),
            amount=Decimal("500.00"),
            payment_method=PaymentMethod.CASH,
            status=PaymentStatus.PENDING,
        )

        cash_payments, total = repo.get_list(
            sample_company_id,
            payment_method=PaymentMethod.CASH,
        )

        assert len(cash_payments) == 1
        assert cash_payments[0].payment_method == PaymentMethod.CASH

    def test_get_list_filter_by_date_range(self, db_session, sample_company_id):
        """Фильтр по диапазону дат"""
        repo = PaymentRepository(db_session)

        today = date.today()
        yesterday = today - timedelta(days=1)
        last_week = today - timedelta(days=7)

        repo.create(
            company_id=sample_company_id,
            payment_type=PaymentType.INCOMING,
            payment_number="PAY-TODAY",
            payment_date=today,
            amount=Decimal("1000.00"),
            status=PaymentStatus.PENDING,
        )
        repo.create(
            company_id=sample_company_id,
            payment_type=PaymentType.INCOMING,
            payment_number="PAY-YESTERDAY",
            payment_date=yesterday,
            amount=Decimal("2000.00"),
            status=PaymentStatus.PENDING,
        )
        repo.create(
            company_id=sample_company_id,
            payment_type=PaymentType.INCOMING,
            payment_number="PAY-LAST-WEEK",
            payment_date=last_week,
            amount=Decimal("3000.00"),
            status=PaymentStatus.PENDING,
        )

        recent, total = repo.get_list(
            sample_company_id,
            date_from=today - timedelta(days=3),
        )

        assert total == 2  # today и yesterday


class TestPaymentRepositoryUpdate:
    """Тесты обновления платежа"""

    def test_update_payment(self, db_session, sample_incoming_payment_data):
        """Обновление платежа"""
        repo = PaymentRepository(db_session)

        payment = repo.create(**sample_incoming_payment_data)
        updated = repo.update(
            payment.id,
            amount=Decimal("75000.00"),
            description="Обновлённое описание",
        )

        assert updated.amount == Decimal("75000.00")
        assert updated.description == "Обновлённое описание"

    def test_update_status(self, db_session, sample_incoming_payment_data):
        """Обновление статуса"""
        repo = PaymentRepository(db_session)

        payment = repo.create(**sample_incoming_payment_data)
        assert payment.status == PaymentStatus.PENDING

        updated = repo.update_status(payment.id, PaymentStatus.COMPLETED)

        assert updated.status == PaymentStatus.COMPLETED
        assert updated.completed_at is not None

    def test_update_status_with_error(self, db_session, sample_incoming_payment_data):
        """Обновление статуса c ошибкой"""
        repo = PaymentRepository(db_session)

        payment = repo.create(**sample_incoming_payment_data)

        updated = repo.update_status(
            payment.id,
            PaymentStatus.FAILED,
            error_message="Недостаточно средств",
        )

        assert updated.status == PaymentStatus.FAILED
        assert updated.error_message == "Недостаточно средств"

    def test_set_transaction(self, db_session, sample_incoming_payment_data):
        """Привязка проводки к платежу"""
        repo = PaymentRepository(db_session)

        payment = repo.create(**sample_incoming_payment_data)
        transaction_id = uuid4()

        updated = repo.set_transaction(payment.id, transaction_id)

        assert updated.transaction_id == transaction_id


class TestPaymentRepositoryDelete:
    """Тесты удаления платежа"""

    def test_delete_pending_payment(self, db_session, sample_incoming_payment_data):
        """Удаление ожидающего платежа"""
        repo = PaymentRepository(db_session)

        payment = repo.create(**sample_incoming_payment_data)
        result = repo.delete(payment.id)

        assert result is True
        assert repo.get_by_id(payment.id) is None

    def test_delete_completed_payment_fails(
        self, db_session, sample_incoming_payment_data
    ):
        """Удаление проведённого платежа — ошибка"""
        repo = PaymentRepository(db_session)

        sample_incoming_payment_data["status"] = PaymentStatus.COMPLETED
        payment = repo.create(**sample_incoming_payment_data)

        with pytest.raises(ValueError) as exc_info:
            repo.delete(payment.id)

        assert "completed" in str(exc_info.value).lower()

    def test_delete_not_found(self, db_session):
        """Удаление несуществующего — ошибка"""
        repo = PaymentRepository(db_session)

        with pytest.raises(NotFoundError):
            repo.delete(uuid4())


class TestPaymentTotals:
    """Тесты расчёта итогов"""

    def test_get_total_by_type(self, db_session, sample_company_id):
        """Расчёт суммы по типу платежей"""
        repo = PaymentRepository(db_session)

        # Входящие проведённые
        for i, amount in enumerate([1000, 2000, 3000]):
            repo.create(
                company_id=sample_company_id,
                payment_type=PaymentType.INCOMING,
                payment_number=f"PAY-IN-{i}",
                payment_date=date.today(),
                amount=Decimal(str(amount)),
                status=PaymentStatus.COMPLETED,
            )

        # Входящий непроведённый (не должен учитываться)
        repo.create(
            company_id=sample_company_id,
            payment_type=PaymentType.INCOMING,
            payment_number="PAY-IN-PENDING",
            payment_date=date.today(),
            amount=Decimal("5000.00"),
            status=PaymentStatus.PENDING,
        )

        total = repo.get_total_by_type(sample_company_id, PaymentType.INCOMING)

        assert total == Decimal("6000.00")  # 1000 + 2000 + 3000

    def test_get_total_zero_if_no_completed(self, db_session, sample_company_id):
        """Нулевая сумма если нет проведённых"""
        repo = PaymentRepository(db_session)

        repo.create(
            company_id=sample_company_id,
            payment_type=PaymentType.INCOMING,
            payment_number="PAY-PENDING",
            payment_date=date.today(),
            amount=Decimal("10000.00"),
            status=PaymentStatus.PENDING,
        )

        total = repo.get_total_by_type(sample_company_id, PaymentType.INCOMING)

        assert total == Decimal("0")


class TestPaymentAutoNumbering:
    """Тесты автонумерации платежей"""

    def test_get_next_number_first_incoming(self, db_session, sample_company_id):
        """Первый номер входящего платежа"""
        repo = PaymentRepository(db_session)

        number = repo.get_next_number(
            company_id=sample_company_id,
            payment_type=PaymentType.INCOMING,
            prefix="PAY",
            year=2024,
        )

        assert number == "PAY-IN-2024-0001"

    def test_get_next_number_first_outgoing(self, db_session, sample_company_id):
        """Первый номер исходящего платежа"""
        repo = PaymentRepository(db_session)

        number = repo.get_next_number(
            company_id=sample_company_id,
            payment_type=PaymentType.OUTGOING,
            prefix="PAY",
            year=2024,
        )

        assert number == "PAY-OUT-2024-0001"

    def test_get_next_number_increments(self, db_session, sample_company_id):
        """Инкремент номера"""
        repo = PaymentRepository(db_session)

        for _ in range(3):
            number = repo.get_next_number(
                sample_company_id, PaymentType.INCOMING, "PAY", 2024
            )
            repo.create(
                company_id=sample_company_id,
                payment_type=PaymentType.INCOMING,
                payment_number=number,
                payment_date=date.today(),
                amount=Decimal("1000.00"),
                status=PaymentStatus.PENDING,
            )

        next_number = repo.get_next_number(
            sample_company_id, PaymentType.INCOMING, "PAY", 2024
        )

        assert next_number == "PAY-IN-2024-0004"

    def test_get_next_number_independent_types(self, db_session, sample_company_id):
        """Независимая нумерация для входящих и исходящих"""
        repo = PaymentRepository(db_session)

        # Создаём входящий
        repo.create(
            company_id=sample_company_id,
            payment_type=PaymentType.INCOMING,
            payment_number="PAY-IN-2024-0001",
            payment_date=date.today(),
            amount=Decimal("1000.00"),
            status=PaymentStatus.PENDING,
        )

        # Следующий исходящий — c 0001
        out_number = repo.get_next_number(
            sample_company_id, PaymentType.OUTGOING, "PAY", 2024
        )

        assert out_number == "PAY-OUT-2024-0001"
