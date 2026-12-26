"""RogueAI FastAPI entrypoint (re-exports modular backend.app.main)."""

from __future__ import annotations

import os

from backend.app.core.config import settings
from backend.app.main import app, create_app
from backend.app.models.research import (
    DownloadRequest,
    ErrorResponse,
    HealthResponse,
    ResearchRequest,
    ResearchResponse,
    Source,
)
from backend.app.services.research_service import run_research_pipeline_lazy
from backend.app.utils.text import (
    clean_report_text,
    extract_sources,
    extract_verdict,
    normalize_pipeline_result,
)

__all__ = [
    "app",
    "create_app",
    "settings",
    "DownloadRequest",
    "ErrorResponse",
    "HealthResponse",
    "ResearchRequest",
    "ResearchResponse",
    "Source",
    "run_research_pipeline_lazy",
    "clean_report_text",
    "extract_sources",
    "extract_verdict",
    "normalize_pipeline_result",
]

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8000")),
    )
