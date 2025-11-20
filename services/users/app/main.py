"""
Users Service - управление пользователями и аутентификация
"""

from fastapi import FastAPI
from fastapi.responses import JSONResponse

app = FastAPI(
    title="Users Service",
    description="Сервис управления пользователями и аутентификации",
    version="0.1.0",
)


@app.get("/health")
async def health_check():
    """Health check endpoint для Kubernetes"""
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
    return {"message": "Users Service is running", "version": "0.1.0"}
