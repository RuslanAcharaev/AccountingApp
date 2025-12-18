"""Kafka Consumer для получения событий"""

import json
from typing import Callable

from kafka import KafkaConsumer
from kafka.errors import KafkaError

from shared.utils.config import get_kafka_servers
from shared.utils.logger import get_logger

logger = get_logger(__name__)


class EventConsumer:
    """Kafka Consumer для получения событий"""

    def __init__(
        self,
        topics: list[str],
        group_id: str,
        bootstrap_servers: str | None = None,
        auto_offset_reset: str = "earliest",
    ):
        """
        Инициализация consumer.

        Args:
            topics: Список топиков для подписки
            group_id: ID группы consumer'ов
            bootstrap_servers: Адреса Kafka серверов (если None, берется из настроек)
            auto_offset_reset: Откуда начинать чтение ('earliest' или 'latest')
        """
        self.bootstrap_servers = bootstrap_servers or get_kafka_servers()
        self.topics = topics
        self.group_id = group_id
        self.auto_offset_reset = auto_offset_reset
        self._consumer: KafkaConsumer | None = None

    def _get_consumer(self) -> KafkaConsumer:
        """Получить или создать consumer"""
        if self._consumer is None:
            self._consumer = KafkaConsumer(
                *self.topics,
                bootstrap_servers=self.bootstrap_servers.split(","),
                group_id=self.group_id,
                value_deserializer=lambda m: json.loads(m.decode("utf-8")),
                key_deserializer=lambda k: k.decode("utf-8") if k else None,
                auto_offset_reset=self.auto_offset_reset,
                enable_auto_commit=True,
                auto_commit_interval_ms=1000,
            )
        return self._consumer

    def consume(
        self,
        event_handler: Callable[[dict], None],
        timeout_ms: int = 1000,
    ):
        """
        Получить и обработать события.

        Args:
            event_handler: Функция-обработчик события (принимает dict c данными события)
            timeout_ms: Таймаут ожидания сообщений в миллисекундах
        """
        try:
            consumer = self._get_consumer()
            for message in consumer:
                try:
                    event_data = message.value
                    logger.debug(
                        f"Received event: {event_data.get('event_type')} "
                        f"from topic={message.topic}, partition={message.partition}, offset={message.offset}"
                    )
                    event_handler(event_data)
                except Exception as e:
                    logger.error(f"Error processing event: {e}", exc_info=True)
        except KafkaError as e:
            logger.error(f"Kafka consumer error: {e}")
        except Exception as e:
            logger.error(f"Unexpected error in consumer: {e}", exc_info=True)

    def consume_with_timeout(
        self,
        event_handler: Callable[[dict], None],
        timeout_ms: int = 1000,
    ):
        """
        Получить события c таймаутом (неблокирующий режим).

        Args:
            event_handler: Функция-обработчик события
            timeout_ms: Таймаут ожидания сообщений в миллисекундах
        """
        try:
            consumer = self._get_consumer()
            messages = consumer.poll(timeout_ms=timeout_ms)
            for topic_partition, message_list in messages.items():
                for message in message_list:
                    try:
                        event_data = message.value
                        logger.debug(
                            f"Received event: {event_data.get('event_type')} "
                            f"from topic={topic_partition.topic}, "
                            f"partition={topic_partition.partition}, offset={message.offset}"
                        )
                        event_handler(event_data)
                    except Exception as e:
                        logger.error(f"Error processing event: {e}", exc_info=True)
        except KafkaError as e:
            logger.error(f"Kafka consumer error: {e}")
        except Exception as e:
            logger.error(f"Unexpected error in consumer: {e}", exc_info=True)

    def close(self):
        """Закрыть consumer"""
        if self._consumer:
            self._consumer.close()
            self._consumer = None
            logger.info("Kafka consumer closed")
