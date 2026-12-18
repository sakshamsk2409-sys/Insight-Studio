import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api import (
    routes_charts,
    routes_dashboards,
    routes_datasets,
    routes_exports,
    routes_quality,
    routes_query,
    routes_stats,
)
from app.config import settings
from app.schemas.common import HealthResponse

logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO))


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description="Local-first business analytics, profiling, querying, and dashboard API.",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    @app.get("/api/health", response_model=HealthResponse, tags=["system"])
    def health() -> HealthResponse:
        return HealthResponse(status="ok", app_name=settings.app_name)

    app.include_router(routes_datasets.router)
    app.include_router(routes_quality.router)
    app.include_router(routes_stats.router)
    app.include_router(routes_query.router)
    app.include_router(routes_charts.router)
    app.include_router(routes_dashboards.router)
    app.include_router(routes_exports.router)

    return app


app = create_app()
