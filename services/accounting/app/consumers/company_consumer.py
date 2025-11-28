"""Consumer для обработки событий o компаниях"""

import threading

from shared.cache.company_cache import CompanyCache, get_company_cache
from shared.models.events import (
    CompanyCreatedEvent,
    CompanyDeletedEvent,
    CompanyUpdatedEvent,
    EventType,
)
from shared.utils.kafka_consumer import EventConsumer
from shared.utils.logger import get_logger

logger = get_logger(__name__)


class CompanyConsumer:
    """Consumer для обработки событий o компаниях"""

    def __init__(self, cache: CompanyCache | None = None):
        """Инициализация consumer"""
        self.consumer = EventConsumer(
            topics=["companies"],
            group_id="accounting-service-companies",
            auto_offset_reset="earliest",
        )
        self.cache = cache or get_company_cache()
        self._running = False
        self._thread: threading.Thread | None = None

    def _handle_event(self, event_data: dict):
        """
        Обработать событие o компании.

        Args:
            event_data: Данные события
        """
        event_type = event_data.get("event_type")
        company_id = event_data.get("company_id")

        if not company_id:
            logger.warning(f"Event {event_type} missing company_id")
            return

        try:
            if event_type == EventType.COMPANY_CREATED:
                self._handle_company_created(event_data)
            elif event_type == EventType.COMPANY_UPDATED:
                self._handle_company_updated(event_data)
            elif event_type == EventType.COMPANY_DELETED:
                self._handle_company_deleted(event_data)
            else:
                logger.warning(f"Unknown event type: {event_type}")
        except Exception as e:
            logger.error(
                f"Error handling event {event_type} for company {company_id}: {e}",
                exc_info=True,
            )

    def _handle_company_created(self, event_data: dict):
        """Обработать событие создания компании"""
        try:
            event = CompanyCreatedEvent(**event_data)
            self.cache.add_company(
                company_id=event.company_id,
                name=event.name,
            )
            logger.info(f"Company created: {event.company_id}, name={event.name}")

        except Exception as e:
            logger.error(f"Error processing company.created event: {e}", exc_info=True)

    def _handle_company_updated(self, event_data: dict):
        """Обработать событие обновления компании"""
        try:
            event = CompanyUpdatedEvent(**event_data)
            name = event_data.get("changes", {}).get("name")

            self.cache.add_company(
                company_id=event.company_id,
                name=name,
            )
            logger.info(f"Company updated: {event.company_id}")

        except Exception as e:
            logger.error(f"Error processing company.updated event: {e}", exc_info=True)

    def _handle_company_deleted(self, event_data: dict):
        """Обработать событие удаления компании"""
        try:
            event = CompanyDeletedEvent(**event_data)
            self.cache.remove_company(event.company_id)
            logger.info(f"Company deleted: {event.company_id}")
            # Пометить все связанные счета и транзакции как неактивные или удалить их
        except Exception as e:
            logger.error(f"Error processing company.deleted event: {e}", exc_info=True)

    def _consume_loop(self):
        """Цикл обработки событий (запускается в отдельном потоке)"""
        logger.info("Starting company events consumer")
        self._running = True

        while self._running:
            try:
                self.consumer.consume_with_timeout(
                    event_handler=self._handle_event,
                    timeout_ms=1000,
                )
            except Exception as e:
                logger.error(f"Error in consumer loop: {e}", exc_info=True)
                if self._running:
                    import time

                    time.sleep(1)  # Небольшая задержка перед повтором

        logger.info("Company events consumer stopped")

    def start(self):
        """Запустить consumer в отдельном потоке"""
        if self._running:
            logger.warning("Consumer is already running")
            return

        self._thread = threading.Thread(target=self._consume_loop, daemon=True)
        self._thread.start()
        logger.info("Company consumer thread started")

    def stop(self):
        """Остановить consumer"""
        logger.info("Stopping company events consumer")
        self._running = False
        self.consumer.close()
        if self._thread:
            self._thread.join(timeout=5)
            logger.info("Company consumer thread stopped")
