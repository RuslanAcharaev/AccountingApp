"""Kafka consumers для обработки событий"""

from app.consumers.company_consumer import CompanyConsumer
from app.consumers.payment_consumer import PaymentConsumer

__all__ = ["CompanyConsumer", "PaymentConsumer"]
