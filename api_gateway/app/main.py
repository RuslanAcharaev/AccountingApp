"""
API Gateway - единая точка входа для всех микросервисов
"""

import os
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request, status
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse, JSONResponse

from app.middleware.cache import CacheMiddleware
from app.middleware.rate_limit import RateLimitMiddleware
from app.openapi_aggregator import OpenAPIAggregator
from app.routing import ServiceRouter
from shared.utils.config import get_settings
from shared.utils.logger import get_logger, setup_logging

# Настройка логирования
setup_logging()
logger = get_logger(__name__)

# Получение настроек
settings = get_settings()

# Redis URL
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")

# HTTP клиент для проксирования
http_client: httpx.AsyncClient | None = None

# Роутер сервисов
service_router: ServiceRouter | None = None

# Агрегатор OpenAPI
openapi_aggregator: OpenAPIAggregator | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Управление жизненным циклом приложения"""
    global http_client, service_router, openapi_aggregator

    # Startup
    logger.info(f"Starting {settings.app_name} - API Gateway")

    http_client = httpx.AsyncClient(timeout=30.0)
    service_router = ServiceRouter(http_client)
    openapi_aggregator = OpenAPIAggregator(http_client, ServiceRouter.SERVICE_URLS)

    logger.info("API Gateway started successfully")
    yield

    # Shutdown
    logger.info("Shutting down API Gateway")
    if http_client:
        await http_client.aclose()


app = FastAPI(
    title="API Gateway",
    description="Единая точка входа для всех микросервисов AccountingApp",
    version="0.1.0",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)

# Middleware
app.add_middleware(CacheMiddleware, redis_url=REDIS_URL)
app.add_middleware(RateLimitMiddleware, redis_url=REDIS_URL)


@app.get("/openapi.json", include_in_schema=False)
async def get_openapi_schema(refresh: bool = False):
    """Агрегированная OpenAPI схема co всех сервисов"""
    if openapi_aggregator is None:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"error": "Aggregator not initialized"},
        )

    schema = await openapi_aggregator.get_aggregated_schema(force_refresh=refresh)
    return JSONResponse(content=schema)


@app.get("/docs", include_in_schema=False)
async def swagger_ui() -> HTMLResponse:
    """Swagger UI c агрегированной документацией"""
    return get_swagger_ui_html(
        openapi_url="/openapi.json",
        title="AccountingApp API - Swagger UI",
        swagger_favicon_url="https://fastapi.tiangolo.com/img/favicon.png",
    )


@app.get("/health", include_in_schema=False)
async def health_check():
    """Health check endpoint"""
    return JSONResponse(
        status_code=200, content={"status": "healthy", "service": "api-gateway"}
    )


@app.get("/ready", include_in_schema=False)
async def readiness_check():
    """Readiness check endpoint"""
    return JSONResponse(
        status_code=200, content={"status": "ready", "service": "api-gateway"}
    )


@app.get("/", include_in_schema=False)
async def root():
    """Корневой endpoint c навигацией"""
    return {
        "message": "API Gateway is running",
        "version": "0.1.0",
        "documentation": {
            "swagger": "/docs",
            "openapi_json": "/openapi.json",
            "refresh_docs": "/openapi.json?refresh=true",
        },
        "services": list(ServiceRouter.SERVICE_URLS.keys()),
    }


@app.api_route(
    "/api/{path:path}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"],
    include_in_schema=False,
)
async def proxy_request(request: Request, path: str):
    """
    Проксирование запросов к downstream сервисам.
    """
    if service_router is None:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"error": "Gateway not initialized"},
        )

    full_path = f"/api/{path}"
    return await service_router.route_request(request, full_path)
