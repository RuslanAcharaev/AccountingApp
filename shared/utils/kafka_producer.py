"""Kafka Producer для отправки событий"""

import json

from kafka import KafkaProducer
from kafka.errors import KafkaError

from shared.models.events import BaseEvent
from shared.utils.config import get_kafka_servers
from shared.utils.logger import get_logger

logger = get_logger(__name__)


class EventProducer:
    """Kafka Producer для отправки событий"""

    def __init__(self, bootstrap_servers: str | None = None):
        """
        Инициализация producer.

        Args:
            bootstrap_servers: Адреса Kafka серверов (если None, берется из настроек)
        """
        self.bootstrap_servers = bootstrap_servers or get_kafka_servers()
        self._producer: KafkaProducer | None = None

    def _get_producer(self) -> KafkaProducer:
        """Получить или создать producer"""
        if self._producer is None:
            self._producer = KafkaProducer(
                bootstrap_servers=self.bootstrap_servers.split(","),
                value_serializer=lambda v: json.dumps(v, default=str).encode("utf-8"),
                key_serializer=lambda k: k.encode("utf-8") if k else None,
                acks="all",  # Ждем подтверждения от всех реплик
                retries=3,
                max_in_flight_requests_per_connection=1,
            )
        return self._producer

    def send_event(self, event: BaseEvent, topic: str, key: str | None = None) -> bool:
        """
        Отправить событие в Kafka.

        Args:
            event: Событие для отправки
            topic: Топик Kafka
            key: Ключ для партиционирования (опционально)

        Returns:
            True если событие успешно отправлено, False в противном случае
        """
        try:
            producer = self._get_producer()
            event_dict = event.model_dump()
            future = producer.send(topic, value=event_dict, key=key)
            # Ждем подтверждения отправки
            record_metadata = future.get(timeout=10)
            logger.info(
                f"Event sent: {event.event_type} to topic={record_metadata.topic}, "
                f"partition={record_metadata.partition}, offset={record_metadata.offset}"
            )
            return True
        except KafkaError as e:
            logger.error(f"Failed to send event {event.event_type}: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error sending event {event.event_type}: {e}")
            return False

    def close(self):
        """Закрыть producer"""
        if self._producer:
            self._producer.close()
            self._producer = None
            logger.info("Kafka producer closed")


# Глобальный экземпляр producer (singleton)
_producer_instance: EventProducer | None = None


def get_producer() -> EventProducer:
    """
    Получить глобальный экземпляр producer.

    Returns:
        Экземпляр EventProducer
    """
    global _producer_instance
    if _producer_instance is None:
        _producer_instance = EventProducer()
    return _producer_instance


def send_event(event: BaseEvent, topic: str, key: str | None = None) -> bool:
    """
    Удобная функция для отправки события.

    Args:
        event: Событие для отправки
        topic: Топик Kafka
        key: Ключ для партиционирования (опционально)

    Returns:
        True если событие успешно отправлено, False в противном случае
    """
    producer = get_producer()
    return producer.send_event(event, topic, key)
