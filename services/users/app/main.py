"""
Users Service - управление пользователями и аутентификация
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from shared.utils.config import get_settings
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
