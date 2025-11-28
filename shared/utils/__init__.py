"""Общие утилиты для всех сервисов"""

from shared.utils.config import get_settings
from shared.utils.exceptions import (
    AccountingAppException,
    DatabaseError,
    NotFoundError,
    ValidationError,
)
from shared.utils.http_client import HTTPClient, ServiceUnavailableException
from shared.utils.kafka_consumer import EventConsumer
from shared.utils.kafka_producer import EventProducer, get_producer, send_event
from shared.utils.logger import get_logger, setup_logging

__all__ = [
    "get_logger",
    "setup_logging",
    "get_settings",
    "AccountingAppException",
    "NotFoundError",
    "ValidationError",
    "DatabaseError",
    "HTTPClient",
    "ServiceUnavailableException",
    "EventProducer",
    "EventConsumer",
    "get_producer",
    "send_event",
]
