"""Service layer for running and streaming adaptive research."""

from __future__ import annotations

import asyncio
from typing import Any

from backend.app.core.config import settings
from backend.app.models.research import ResearchResponse
from backend.app.utils.text import normalize_pipeline_result


def run_research_pipeline_lazy(topic: str) -> dict[str, Any]:
    """Import the heavy LangChain pipeline only when a request needs it."""
    from pipeline import run_research_pipeline

    return run_research_pipeline(topic)


async def execute_research(
    topic: str,
    mode: str = "deep",
    budget: dict[str, Any] | None = None,
) -> ResearchResponse:
    """Execute adaptive research within configured timeout and normalize output."""
    from pipeline import run_adaptive_research, state_to_pipeline_dict

    state = await asyncio.wait_for(
        run_adaptive_research(topic=topic, mode=mode, budget=budget),
        timeout=settings.request_timeout_seconds,
    )
    raw_result = state_to_pipeline_dict(state)
    return normalize_pipeline_result(topic=topic, result=raw_result)
