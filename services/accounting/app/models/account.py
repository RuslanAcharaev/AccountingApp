"""SQLAlchemy модель бухгалтерского счета"""

from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Numeric,
    String,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import relationship

from shared.database.base import Base
from shared.models.accounting import AccountType


class Account(Base):
    """SQLAlchemy модель бухгалтерского счета"""

    __tablename__ = "accounts"

    id = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid4, index=True)
    company_id = Column(PGUUID(as_uuid=True), nullable=False, index=True)
    number = Column(String(20), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    type = Column(Enum(AccountType), nullable=False)
    parent_account_id = Column(
        PGUUID(as_uuid=True), ForeignKey("accounts.id"), nullable=True, index=True
    )
    balance = Column(Numeric(15, 2), default=Decimal("0.00"), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at = Column(
        DateTime, nullable=True, onupdate=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    parent_account = relationship("Account", remote_side=[id], backref="sub_accounts")
    debit_transactions = relationship(
        "Transaction",
        foreign_keys="Transaction.debit_account_id",
        back_populates="debit_account",
    )
    credit_transactions = relationship(
        "Transaction",
        foreign_keys="Transaction.credit_account_id",
        back_populates="credit_account",
    )

    def __repr__(self) -> str:
        return f"<Account(id={self.id}, number={self.number}, name={self.name}, balance={self.balance})>"
