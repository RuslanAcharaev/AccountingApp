"""
Accounting Service - основная бизнес-логика бухгалтерии
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.v1 import accounts, transactions
from app.consumers.company_consumer import CompanyConsumer
from app.consumers.payment_consumer import PaymentConsumer
from app.consumers.tax_declaration_consumer import TaxDeclarationConsumer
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
company_consumer: CompanyConsumer | None = None
payment_consumer: PaymentConsumer | None = None
tax_declaration_consumer: TaxDeclarationConsumer | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Управление жизненным циклом приложения"""
    global company_consumer
    global payment_consumer
    global tax_declaration_consumer
    # Startup
    logger.info(f"Starting {settings.app_name} - Accounting Service")
    logger.info(f"Database URL: {settings.database_url[:20]}...")

    try:
        company_consumer = CompanyConsumer()
        company_consumer.start()
        logger.info("Company events consumer started")
    except Exception as e:
        logger.error(f"Failed to start company consumer: {e}", exc_info=True)

    try:
        payment_consumer = PaymentConsumer()
        payment_consumer.start()
        logger.info("Payment events consumer started")
    except Exception as e:
        logger.error(f"Failed to start payment consumer: {e}", exc_info=True)

    try:
        tax_declaration_consumer = TaxDeclarationConsumer()
        tax_declaration_consumer.start()
        logger.info("Tax declaration events consumer started")
    except Exception as e:
        logger.error(f"Failed to start tax declaration consumer: {e}", exc_info=True)

    yield

    # Shutdown
    logger.info("Shutting down Accounting Service")

    # Останавливаем Kafka consumer
    if company_consumer:
        try:
            company_consumer.stop()
            logger.info("Company events consumer stopped")
        except Exception as e:
            logger.error(f"Error stopping company consumer: {e}", exc_info=True)

    if payment_consumer:
        try:
            payment_consumer.stop()
            logger.info("Payment events consumer stopped")
        except Exception as e:
            logger.error(f"Error stopping payment consumer: {e}", exc_info=True)

    if tax_declaration_consumer:
        try:
            tax_declaration_consumer.stop()
            logger.info("Tax declaration events consumer stopped")
        except Exception as e:
            logger.error(f"Error stopping tax declaration consumer: {e}", exc_info=True)


app = FastAPI(
    title="Accounting Service",
    description="Сервис основной бизнес-логики бухгалтерии",
    version="0.1.0",
    lifespan=lifespan,
)

# Подключаем роуты
app.include_router(accounts.router)
app.include_router(transactions.router)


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


@app.get("/health")
async def health_check():
    """Health check endpoint для Kubernetes"""
    logger.debug("Health check requested")
    return JSONResponse(
        status_code=200, content={"status": "healthy", "service": "accounting-service"}
    )


@app.get("/ready")
async def readiness_check():
    """Readiness check endpoint для Kubernetes"""
    checks = {
        "database": False,
        "redis": False,
        "consumers": False,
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

    # Проверяем consumers
    checks["consumers"] = (
        company_consumer is not None
        and payment_consumer is not None
        and tax_declaration_consumer is not None
    )
    if not checks["consumers"]:
        logger.warning("Consumers are not running")

    # Если критичные компоненты недоступны — возвращаем 503
    if not checks["database"]:
        return JSONResponse(
            status_code=503,
            content={"status": "unhealthy", "checks": checks},
        )

    return JSONResponse(
        status_code=200,
        content={"status": "ready", "checks": checks, "service": "accounting-service"},
    )


@app.get("/")
async def root():
    """Корневой endpoint"""
    logger.info("Root endpoint accessed")
    return {
        "message": "Accounting Service is running",
        "version": "0.1.0",
        "app_name": settings.app_name,
    }
