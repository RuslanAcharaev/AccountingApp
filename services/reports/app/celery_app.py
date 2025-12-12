"""Конфигурация Celery"""

import os

from celery import Celery

# Настройки Redis
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")

# Создаём приложение Celery
celery_app = Celery(
    "reports",
    broker=REDIS_URL,
    backend=REDIS_URL,
    include=[
        "app.tasks.report_tasks",
        "app.tasks.fns_tasks",
    ],
)

# Конфигурация
celery_app.conf.update(
    # Сериализация
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    # Таймауты
    task_time_limit=300,  # 5 минут максимум на задачу
    task_soft_time_limit=240,  # Мягкий лимит — 4 минуты
    # Результаты
    result_expires=3600,  # Хранить результаты 1 час
    # Retry
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    # Timezone
    timezone="UTC",
    enable_utc=True,
)

# Периодические задачи (Celery Beat)
celery_app.conf.beat_schedule = {
    # Проверка статусов ФНС каждые 2 минуты
    "check-fns-statuses": {
        "task": "app.tasks.fns_tasks.check_pending_fns_submissions",
        "schedule": 120.0,
    },
}
