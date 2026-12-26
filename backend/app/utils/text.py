"""Text normalization, source extraction, and pipeline result helpers."""

from __future__ import annotations

import re
from typing import Any

from backend.app.models.research import ResearchResponse, Source

URL_PATTERN = re.compile(r"https?://[^\s\])}>\"']+", re.IGNORECASE)


def stringify(value: Any) -> str:
    """Convert LangChain outputs and regular Python values into clean text."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if hasattr(value, "content"):
        return str(value.content)
    return str(value)


def clean_report_text(report: Any) -> str:
    """Normalize report text for API clients without changing its meaning."""
    text = stringify(report)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]+$", "", text, flags=re.MULTILINE)
    return text.strip()


def extract_sources(*values: Any) -> list[Source]:
    """Extract unique URLs from pipeline output and return API-safe sources."""
    seen: set[str] = set()
    sources: list[Source] = []

    for value in values:
        text = stringify(value)
        for raw_url in URL_PATTERN.findall(text):
            url = raw_url.rstrip(".,;:")
            if url in seen:
                continue
            seen.add(url)
            sources.append(Source(url=url))

    return sources


def extract_verdict(feedback: Any) -> str | None:
    """Extract a compact critic verdict when the feedback contains one."""
    text = stringify(feedback).strip()
    if not text:
        return None

    verdict_match = re.search(
        r"(?:verdict|overall)\s*[:\-]\s*(.+)",
        text,
        flags=re.IGNORECASE,
    )
    if verdict_match:
        return verdict_match.group(1).splitlines()[0].strip()

    first_line = text.splitlines()[0].strip()
    return first_line[:180] if first_line else None


def normalize_pipeline_result(topic: str, result: dict[str, Any]) -> ResearchResponse:
    """Map the AI pipeline dictionary into the public API response contract."""
    report = clean_report_text(result.get("report"))
    feedback = clean_report_text(result.get("feedback"))
    search_output = result.get("search_results") or result.get("search_result")
    scraped_content = result.get("scraped_content")

    if not report:
        raise ValueError("Research pipeline completed but returned an empty report.")

    return ResearchResponse(
        topic=topic,
        research_id=result.get("research_id"),
        mode=result.get("mode"),
        report=report,
        feedback=feedback or None,
        verdict=extract_verdict(feedback),
        sources=extract_sources(search_output, scraped_content, report),
        iterations=result.get("iterations"),
        knowledge_gaps=result.get("knowledge_gaps") or [],
        resource_usage=result.get("resource_usage"),
    )
