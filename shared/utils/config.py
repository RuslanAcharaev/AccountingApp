"""Утилиты для работы c конфигурацией"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class AppSettings(BaseSettings):
    """Базовые настройки приложения"""

    app_name: str = "AccountingApp"
    app_version: str = "0.1.0"
    debug: bool = False

    # Database
    database_url: str = (
        "postgresql://accounting_user:accounting_pass@postgres:5432/accounting_db"
    )

    # Redis
    redis_url: str = "redis://redis:6379/0"

    # Kafka
    kafka_bootstrap_servers: str = "localhost:9092"

    # Security
    secret_key: str = "change-me-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30

    # Bank Webhook
    bank_webhook_secret: str = "bank-webhook-secret"
    bank_webhook_url: str = "http://payments-service:8000/api/v1/webhooks/bank"
    bank_webhook_timeout: float = 10.0
    bank_webhook_max_age_seconds: int = 300

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache()
def get_settings() -> AppSettings:
    """
    Получить настройки приложения (c кешированием).

    Returns:
        Экземпляр настроек приложения
    """
    return AppSettings()


def get_database_url() -> str:
    """Получить URL базы данных"""
    return get_settings().database_url


def get_redis_url() -> str:
    """Получить URL Redis"""
    return get_settings().redis_url


def get_kafka_servers() -> str:
    """Получить адреса Kafka серверов"""
    return get_settings().kafka_bootstrap_servers
