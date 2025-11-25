"""
Users Service - управление пользователями и аутентификация
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.v1 import auth, companies, users
from shared.utils.config import get_settings
from shared.utils.exceptions import AccountingAppException
from shared.utils.logger import get_logger, setup_logging

# Настройка логирования
setup_logging()
logger = get_logger(__name__)

# Получение настроек
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Управление жизненным циклом приложения"""
    # Startup
    logger.info(f"Starting {settings.app_name} - Users Service")
    logger.info(f"Database URL: {settings.database_url[:20]}...")
    yield
    # Shutdown
    logger.info("Shutting down Users Service")


app = FastAPI(
    title="Users Service",
    description="Сервис управления пользователями и аутентификации",
    version="0.1.0",
    lifespan=lifespan,
)

# Подключаем роуты
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(companies.router)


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
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"error": "Validation error", "details": exc.errors()},
    )


@app.get("/health")
async def health_check():
    """Health check endpoint для Kubernetes"""
    logger.debug("Health check requested")
    return JSONResponse(
        status_code=200, content={"status": "healthy", "service": "users-service"}
    )


@app.get("/ready")
async def readiness_check():
    """Readiness check endpoint для Kubernetes"""
    # TODO: Проверка подключения к БД, Redis и т.д.
    return JSONResponse(
        status_code=200, content={"status": "ready", "service": "users-service"}
    )


@app.get("/")
async def root():
    """Корневой endpoint"""
    logger.info("Root endpoint accessed")
    return {
        "message": "Users Service is running",
        "version": "0.1.0",
        "app_name": settings.app_name,
    }
