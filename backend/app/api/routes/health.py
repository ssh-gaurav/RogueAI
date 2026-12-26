"""Health and root endpoints."""

from __future__ import annotations

from fastapi import APIRouter

from backend.app.core.config import settings
from backend.app.models.research import HealthResponse

router = APIRouter()


@router.get("/")
async def root() -> dict[str, str]:
    """Small root endpoint for humans opening the backend URL."""
    return {
        "status": "ok",
        "service": settings.app_name,
        "docs": "/docs",
        "health": "/api/health",
    }


@router.get("/api/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """Health endpoint suitable for Render checks and monitoring."""
    return HealthResponse(
        status="healthy",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
    )
