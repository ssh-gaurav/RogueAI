"""Pydantic request and response models for RogueAI API."""

from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field, field_validator


class ResearchRequest(BaseModel):
    """Client payload for starting a deep research run."""

    topic: str = Field(
        ...,
        min_length=2,
        max_length=300,
        description="The research topic or question.",
        examples=["Recent advances in AI-powered drug discovery"],
    )
    mode: str = Field(
        default="deep",
        description="Research mode: quick, deep, or advanced.",
    )
    budget: dict[str, Any] | None = Field(
        default=None,
        description="Optional resource budget overrides.",
    )

    @field_validator("topic")
    @classmethod
    def validate_topic(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if not cleaned:
            raise ValueError("Topic cannot be empty.")
        if len(cleaned) < 2:
            raise ValueError("Topic must contain at least 2 characters.")
        return cleaned

    @field_validator("mode")
    @classmethod
    def validate_mode(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in ("quick", "deep", "advanced"):
            raise ValueError("Mode must be one of: quick, deep, advanced.")
        return normalized


class DownloadRequest(BaseModel):
    """Client payload for downloading a generated report as a PDF."""

    topic: str = Field(..., description="The research topic.")
    report: str = Field(..., description="The content of the report.")


class Source(BaseModel):
    """A source discovered from search results, scraped content, or report text."""

    title: str | None = None
    url: str


class ResearchResponse(BaseModel):
    """Structured response returned by /api/research."""

    status: str = "success"
    research_id: str | None = None
    mode: str | None = None
    topic: str
    report: str
    feedback: str | None = None
    verdict: str | None = None
    sources: list[Source] = Field(default_factory=list)
    iterations: int | None = None
    knowledge_gaps: list[str] = Field(default_factory=list)
    resource_usage: dict[str, Any] | None = None


class ErrorResponse(BaseModel):
    """Consistent error response shape for frontend clients."""

    status: str = "error"
    detail: str


class HealthResponse(BaseModel):
    """Health check response for Render and uptime monitors."""

    status: str
    service: str
    version: str
    environment: str
