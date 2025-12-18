"""
Главный файл сервиса платежей
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.v1 import payments, webhooks
from app.consumers.transaction_consumer import TransactionConsumer
from shared.utils.config import get_settings
from shared.utils.exceptions import AccountingAppException
from shared.utils.logger import get_logger, setup_logging
from shared.utils.redis_client import get_redis

# Настройка логирования
setup_logging()
logger = get_logger(__name__)

# Получение настроек
settings = get_settings()

# Глобальный consumer (будет инициализирован в lifespan)
transaction_consumer: TransactionConsumer | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Управление жизненным циклом приложения"""
    global transaction_consumer

    # Startup
    logger.info(f"Starting {settings.app_name} - Payments Service")
    logger.info(f"Database URL: {settings.database_url[:20]}...")

    try:
        transaction_consumer = TransactionConsumer()
        transaction_consumer.start()
        logger.info("Transaction events consumer started")
    except Exception as e:
        logger.error(f"Failed to start transaction consumer: {e}", exc_info=True)

    yield

    # Shutdown
    logger.info("Shutting down Payments Service...")

    if transaction_consumer:
        try:
            transaction_consumer.stop()
            logger.info("Transaction events consumer stopped")
        except Exception as e:
            logger.error(f"Error stopping transaction consumer: {e}", exc_info=True)


app = FastAPI(
    title="Payments Service",
    description="Сервис для управления платежами",
    version="0.1.0",
    lifespan=lifespan,
)

# Подключаем роуты
app.include_router(payments.router)
app.include_router(webhooks.router)


# Обработчики исключений
@app.exception_handler(AccountingAppException)
async def accounting_app_exception_handler(
    request: Request, exc: AccountingAppException
):
    """Обработчик для кастомных исключений"""
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.message, "details": exc.details},
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Обработчик для ошибок валидации Pydantic"""
    logger.warning(f"Validation error: {exc.errors()}")

    details = jsonable_encoder(exc.errors())

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"error": "Validation error", "details": details},
    )


@app.get("/health", tags=["health"])
async def health_check():
    """Health check endpoint для Kubernetes"""
    logger.debug("Health check requested")
    return JSONResponse(
        status_code=200, content={"status": "healthy", "service": "payments-service"}
    )


@app.get("/ready", tags=["health"])
async def readiness_check():
    """Readiness check endpoint для Kubernetes"""
    checks = {
        "database": False,
        "redis": False,
    }

    # Проверяем БД
    try:
        from sqlalchemy import text

        from shared.database.session import SessionLocal

        with SessionLocal() as session:
            session.execute(text("SELECT 1"))
            checks["database"] = True
    except Exception as e:
        logger.warning(f"Database check failed: {e}")

    # Проверяем Redis
    try:
        redis = get_redis()
        checks["redis"] = redis.ping()
    except Exception as e:
        logger.warning(f"Redis check failed: {e}")

    # Если критичные компоненты недоступны — возвращаем 503
    if not checks["database"]:
        return JSONResponse(
            status_code=503,
            content={"status": "unhealthy", "checks": checks},
        )

    return JSONResponse(
        status_code=200,
        content={"status": "ready", "checks": checks, "service": "payments-service"},
    )


@app.get("/", tags=["root"])
async def root():
    """Корневой endpoint"""
    logger.info("Root endpoint accessed")
    return {
        "message": "Payments Service is running",
        "version": "0.1.0",
        "app_name": settings.app_name,
    }
