"""Главный файл сервиса интеграций"""

import asyncio
from contextlib import asynccontextmanager

from app.api.v1.bank import router as bank_router
from app.api.v1.edo import router as edo_router
from app.api.v1.fns import router as fns_router
from app.api.v1.sfr import router as sfr_router
from app.consumers.payment_consumer import payment_bank_consumer
from fastapi import FastAPI

from shared.clients.reports_client import get_reports_client
from shared.utils.logger import get_logger

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Управление жизненным циклом приложения"""

    # === STARTUP ===
    logger.info("Starting Integrations Service...")

    # Запускаем consumer для обработки платежей
    loop = asyncio.get_event_loop()
    payment_bank_consumer.start(loop)
    logger.info("Bank payment consumer started")

    logger.info("Integrations Service started successfully")

    yield

    # === SHUTDOWN ===
    logger.info("Shutting down Integrations Service...")

    payment_bank_consumer.stop()
    get_reports_client().close()

    logger.info("Integrations Service shutdown complete")


app = FastAPI(
    title="Integrations Service",
    description="Сервис интеграций c внешними системами (Банк, ФНС, ЭДО, СФР)",
    version="0.1.0",
    lifespan=lifespan,
)


# Подключаем роутеры
app.include_router(fns_router, prefix="/api/v1/integrations")
app.include_router(bank_router, prefix="/api/v1/integrations")
app.include_router(edo_router, prefix="/api/v1/integrations")
app.include_router(sfr_router, prefix="/api/v1/integrations")


@app.get("/health", tags=["health"])
async def health_check():
    return {
        "status": "healthy",
        "service": "integrations",
        "version": "0.1.0",
    }


@app.get("/ready", tags=["health"])
async def readiness_check():
    return {
        "status": "ready",
        "adapters": {
            "bank": "active",
            "fns": "active",
            "edo": "stub",
            "sfr": "stub",
        },
    }
