"""FastAPI application factory and route registration."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
import os
import traceback

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.app.api.routes.health import router as health_router
from backend.app.api.routes.research import router as research_router
from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.models.research import ErrorResponse


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Create shared resources once and clean them up on shutdown."""
    app.state.executor = ThreadPoolExecutor(max_workers=settings.max_workers)
    logger.info("RogueAI backend started with %s worker threads", settings.max_workers)
    try:
        yield
    finally:
        app.state.executor.shutdown(wait=False, cancel_futures=True)
        logger.info("RogueAI backend shutdown complete")


def create_app() -> FastAPI:
    """Create and configure the RogueAI FastAPI application."""
    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Production-ready API backend for the RogueAI deep research application.",
        lifespan=lifespan,
        responses={
            status.HTTP_500_INTERNAL_SERVER_ERROR: {"model": ErrorResponse},
            status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": ErrorResponse},
        },
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "X-API-Key"],
    )

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        """Log full tracebacks while returning a safe message to the frontend."""
        logger.error(
            "Unhandled error while processing %s %s\n%s",
            request.method,
            request.url.path,
            traceback.format_exc(),
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=ErrorResponse(detail="Internal server error while running research.").model_dump(),
        )

    application.include_router(health_router)
    application.include_router(research_router)

    # Serve built React frontend if dist directory exists at repo root
    repo_root = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
    frontend_dist_path = os.path.join(repo_root, "frontend", "dist")
    if os.path.exists(frontend_dist_path):
        application.mount("/", StaticFiles(directory=frontend_dist_path, html=True), name="static")

    return application


app = create_app()
