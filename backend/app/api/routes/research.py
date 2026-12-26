"""Research, streaming, state inspection, cancellation, and PDF download routes."""

from __future__ import annotations

import asyncio
import json
import traceback
from typing import Any

from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import StreamingResponse

from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.models.research import DownloadRequest, ResearchRequest, ResearchResponse
from backend.app.services.research_service import execute_research
from backend.app.utils.text import normalize_pipeline_result
from utils.pdf_gen import generate_pdf_from_text

router = APIRouter()


@router.post("/api/research", response_model=ResearchResponse)
async def research(request: ResearchRequest, http_request: Request) -> ResearchResponse:
    """Run the adaptive AI research pipeline asynchronously."""
    try:
        return await execute_research(
            topic=request.topic,
            mode=request.mode,
            budget=request.budget,
        )
    except asyncio.TimeoutError as exc:
        logger.warning("Research timed out for topic=%r", request.topic)
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="Research request timed out. Try a narrower topic or increase the timeout.",
        ) from exc
    except HTTPException:
        raise
    except Exception as exc:
        with open("error.log", "w") as f:
            f.write(traceback.format_exc())
        logger.error(
            "Research failed for topic=%r\n%s",
            request.topic,
            traceback.format_exc(),
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to complete research pipeline: {exc}",
        ) from exc


@router.post("/api/research/stream")
async def research_stream(request: ResearchRequest):
    """Stream real-time structured research progress events via SSE."""
    from pipeline import run_adaptive_research, state_to_pipeline_dict

    queue: asyncio.Queue[str | None] = asyncio.Queue()

    async def on_event(event) -> None:
        payload = event.model_dump()
        await queue.put(f"event: {event.event}\ndata: {json.dumps(payload)}\n\n")

    async def runner() -> None:
        try:
            state = await asyncio.wait_for(
                run_adaptive_research(
                    topic=request.topic,
                    mode=request.mode,
                    budget=request.budget,
                    on_event=on_event,
                ),
                timeout=settings.request_timeout_seconds,
            )
            final_dict = state_to_pipeline_dict(state)
            final_resp = normalize_pipeline_result(topic=request.topic, result=final_dict)
            await queue.put(
                f"event: research.result\ndata: {final_resp.model_dump_json()}\n\n"
            )
        except Exception as exc:
            err_payload = json.dumps({"status": "error", "detail": str(exc)})
            await queue.put(f"event: research.error\ndata: {err_payload}\n\n")
        finally:
            await queue.put(None)

    async def event_generator():
        task = asyncio.create_task(runner())
        try:
            while True:
                chunk = await queue.get()
                if chunk is None:
                    break
                yield chunk
        finally:
            if not task.done():
                task.cancel()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/api/research/{research_id}")
async def get_research_state(research_id: str) -> dict[str, Any]:
    """Retrieve the structured state of a research session."""
    from research.schemas import get_state_store

    state = get_state_store().get(research_id)
    if state is None:
        raise HTTPException(status_code=404, detail="Research session not found.")
    return state.model_dump(mode="json")


@router.post("/api/research/{research_id}/cancel")
async def cancel_research(research_id: str) -> dict[str, Any]:
    """Cancel an in-flight research session."""
    from research.schemas import get_state_store

    cancelled = get_state_store().cancel(research_id)
    if not cancelled:
        raise HTTPException(status_code=404, detail="Research session not found.")
    return {"status": "cancelling", "research_id": research_id}


@router.post("/api/download")
async def download_report(request: DownloadRequest):
    """Generate a PDF from the given report text and return it as a download."""
    try:
        pdf_buffer = generate_pdf_from_text(request.topic, request.report)
        safe_topic = "".join(c if c.isalnum() else "_" for c in request.topic)[:20]
        filename = f"research_{safe_topic}.pdf"

        return StreamingResponse(
            pdf_buffer,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except Exception as exc:
        logger.error(
            "Failed to generate PDF for topic=%r\n%s",
            request.topic,
            traceback.format_exc(),
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate PDF report.",
        ) from exc
