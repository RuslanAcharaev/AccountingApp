"""SQLAlchemy модель бухгалтерской проводки"""

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import Column, Date, DateTime, ForeignKey, Numeric, Text
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import relationship

from shared.database.base import Base


class Transaction(Base):
    """SQLAlchemy модель бухгалтерской проводки"""

    __tablename__ = "transactions"

    id = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid4, index=True)
    company_id = Column(PGUUID(as_uuid=True), nullable=False, index=True)
    transaction_date = Column(Date, nullable=False, index=True)
    debit_account_id = Column(
        PGUUID(as_uuid=True), ForeignKey("accounts.id"), nullable=False, index=True
    )
    credit_account_id = Column(
        PGUUID(as_uuid=True), ForeignKey("accounts.id"), nullable=False, index=True
    )
    amount = Column(Numeric(15, 2), nullable=False)
    description = Column(Text, nullable=False)
    document_id = Column(PGUUID(as_uuid=True), nullable=True, index=True)
    created_at = Column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at = Column(
        DateTime, nullable=True, onupdate=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    debit_account = relationship(
        "Account", foreign_keys=[debit_account_id], back_populates="debit_transactions"
    )
    credit_account = relationship(
        "Account",
        foreign_keys=[credit_account_id],
        back_populates="credit_transactions",
    )

    def __repr__(self) -> str:
        return f"<Transaction(id={self.id}, date={self.date}, amount={self.amount})>"
