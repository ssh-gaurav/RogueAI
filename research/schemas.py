"""Structured schemas, budgets, events, and state store for adaptive research."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
import threading
import time
from typing import Any, Literal
import uuid

from pydantic import BaseModel, Field, field_validator


class ResearchMode(str, Enum):
    QUICK = "quick"
    DEEP = "deep"
    ADVANCED = "advanced"


class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
    CANCELLED = "cancelled"


class ResearchStatus(str, Enum):
    CREATED = "created"
    PLANNING = "planning"
    EXECUTING = "executing"
    EVALUATING = "evaluating"
    SYNTHESIZING = "synthesizing"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    FAILED = "failed"


class BudgetConfig(BaseModel):
    """Programmatic resource limits per research run."""

    max_tasks: int = Field(default=6, ge=1, le=30)
    max_search_calls: int = Field(default=8, ge=1, le=50)
    max_tokens: int = Field(default=30000, ge=1000, le=500000)
    max_execution_time: float = Field(default=120.0, ge=5.0, le=600.0)
    max_concurrency: int = Field(default=3, ge=1, le=10)
    max_iterations: int = Field(default=2, ge=1, le=6)
    task_timeout_seconds: float = Field(default=25.0, ge=3.0, le=120.0)
    max_retries: int = Field(default=1, ge=0, le=4)
    scrape_top_sources: int = Field(default=2, ge=0, le=6)

    @classmethod
    def for_mode(cls, mode: ResearchMode | str) -> "BudgetConfig":
        resolved = ResearchMode(mode) if isinstance(mode, str) else mode
        if resolved == ResearchMode.QUICK:
            return cls(
                max_tasks=2,
                max_search_calls=2,
                max_tokens=10000,
                max_execution_time=45.0,
                max_concurrency=2,
                max_iterations=1,
                task_timeout_seconds=15.0,
                max_retries=1,
                scrape_top_sources=1,
            )
        if resolved == ResearchMode.ADVANCED:
            return cls(
                max_tasks=12,
                max_search_calls=15,
                max_tokens=60000,
                max_execution_time=180.0,
                max_concurrency=4,
                max_iterations=3,
                task_timeout_seconds=30.0,
                max_retries=2,
                scrape_top_sources=3,
            )
        # Default: DEEP
        return cls(
            max_tasks=6,
            max_search_calls=8,
            max_tokens=30000,
            max_execution_time=120.0,
            max_concurrency=3,
            max_iterations=2,
            task_timeout_seconds=25.0,
            max_retries=1,
            scrape_top_sources=2,
        )


class ResourceUsage(BaseModel):
    """Tracks live resource consumption against BudgetConfig."""

    tasks_executed: int = 0
    search_calls: int = 0
    scrape_calls: int = 0
    tokens_estimated: int = 0
    iterations_completed: int = 0
    started_monotonic: float = Field(default_factory=time.monotonic)

    def elapsed_seconds(self) -> float:
        return max(0.0, time.monotonic() - self.started_monotonic)

    def add_tokens_from_text(self, text: str) -> None:
        if text:
            self.tokens_estimated += max(1, len(text) // 4)

    def is_time_exceeded(self, budget: BudgetConfig) -> bool:
        return self.elapsed_seconds() >= budget.max_execution_time

    def is_budget_exhausted(self, budget: BudgetConfig) -> str | None:
        if self.is_time_exceeded(budget):
            return f"Execution time limit ({budget.max_execution_time:.0f}s) reached"
        if self.tasks_executed >= budget.max_tasks:
            return f"Maximum task budget ({budget.max_tasks}) reached"
        if self.search_calls >= budget.max_search_calls:
            return f"Maximum search call budget ({budget.max_search_calls}) reached"
        if self.tokens_estimated >= budget.max_tokens:
            return f"Maximum token budget ({budget.max_tokens}) reached"
        return None


class IntentAnalysis(BaseModel):
    """Structured intent classification for routing and scoping."""

    is_research_query: bool = Field(
        description="True if query requires multi-step web research; False for simple greetings or conversational chat."
    )
    objective: str = Field(description="Primary research objective or user goal.")
    scope: str = Field(default="general", description="Scope and domain boundaries.")
    constraints: list[str] = Field(default_factory=list, description="Timeframe, geography, or technical constraints.")
    complexity: Literal["simple", "moderate", "complex"] = Field(default="moderate")
    recommended_mode: ResearchMode = Field(default=ResearchMode.DEEP)


class ResearchTask(BaseModel):
    """A single unit of investigation within a research DAG."""

    id: str = Field(description="Short unique task identifier, e.g. 't1', 't2'.")
    title: str = Field(description="Concise task title.")
    description: str = Field(description="What this task investigates.")
    search_queries: list[str] = Field(default_factory=list, description="Targeted search queries (1-3).")
    tool: Literal["web_search", "scrape_url"] = Field(default="web_search")
    priority: int = Field(default=1, ge=1, le=5, description="1 = highest priority, 5 = lowest.")
    dependencies: list[str] = Field(default_factory=list, description="Task IDs that must complete before this task.")
    status: TaskStatus = Field(default=TaskStatus.PENDING)
    result_summary: str | None = None
    error: str | None = None

    @field_validator("id")
    @classmethod
    def clean_id(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Task id cannot be empty")
        return cleaned


class ResearchPlan(BaseModel):
    """Structured research plan produced by the planner."""

    objective: str
    success_criteria: list[str] = Field(default_factory=list)
    tasks: list[ResearchTask] = Field(default_factory=list)
    rationale: str = ""


class SourceMetadata(BaseModel):
    """Metadata and quality assessment for a discovered source."""

    url: str
    title: str | None = None
    domain: str = ""
    provider: str = "web"
    credibility_score: float = Field(default=0.5, ge=0.0, le=1.0)
    relevance_score: float = Field(default=0.5, ge=0.0, le=1.0)
    freshness_note: str = "unknown"
    discovered_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class EvidenceItem(BaseModel):
    """A single piece of collected, sanitized evidence tied to a source URL."""

    id: str = Field(default_factory=lambda: f"ev_{uuid.uuid4().hex[:8]}")
    task_id: str
    query: str
    source_url: str
    source_title: str | None = None
    excerpt: str
    credibility_score: float = Field(default=0.5, ge=0.0, le=1.0)
    relevance_score: float = Field(default=0.5, ge=0.0, le=1.0)
    is_scraped_fulltext: bool = False


class EvaluationResult(BaseModel):
    """Structured output from the ResearchEvaluator."""

    objectives_satisfied: bool
    confidence_score: float = Field(default=0.5, ge=0.0, le=1.0)
    knowledge_gaps: list[str] = Field(default_factory=list)
    contradictions: list[str] = Field(default_factory=list)
    should_replan: bool = False
    stop_reason: str = ""


class ReplanOutput(BaseModel):
    """Structured follow-up tasks generated during adaptive replanning."""

    tasks: list[ResearchTask] = Field(default_factory=list)
    rationale: str = ""


class ResearchState(BaseModel):
    """Complete mutable state of an adaptive research session."""

    research_id: str = Field(default_factory=lambda: f"res_{uuid.uuid4().hex[:12]}")
    original_query: str
    mode: ResearchMode = ResearchMode.DEEP
    budget: BudgetConfig = Field(default_factory=BudgetConfig)
    status: ResearchStatus = ResearchStatus.CREATED
    intent: IntentAnalysis | None = None
    objectives: list[str] = Field(default_factory=list)
    plan: ResearchPlan | None = None
    tasks: dict[str, ResearchTask] = Field(default_factory=dict)
    executed_queries: set[str] = Field(default_factory=set)
    evidence: list[EvidenceItem] = Field(default_factory=list)
    sources: dict[str, SourceMetadata] = Field(default_factory=dict)
    knowledge_gaps: list[str] = Field(default_factory=list)
    contradictions: list[str] = Field(default_factory=list)
    iterations: int = 0
    resource_usage: ResourceUsage = Field(default_factory=ResourceUsage)
    errors: list[str] = Field(default_factory=list)
    budget_exhausted_reason: str | None = None
    report: str = ""
    feedback: str | None = None
    cancelled: bool = False


class ResearchEvent(BaseModel):
    """Structured real-time progress event for SSE streaming."""

    event: Literal[
        "research.started",
        "research.plan.created",
        "research.task.started",
        "research.task.completed",
        "research.task.failed",
        "research.source.discovered",
        "research.evaluation.completed",
        "research.plan.updated",
        "research.synthesis.started",
        "research.completed",
        "research.cancelled",
        "research.failed",
    ]
    research_id: str
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    summary: str
    data: dict[str, Any] = Field(default_factory=dict)


class ResearchStateStore:
    """Thread-safe in-memory persistence and cancellation registry."""

    def __init__(self, max_entries: int = 200):
        self._lock = threading.RLock()
        self._states: dict[str, ResearchState] = {}
        self._cancel_events: dict[str, threading.Event] = {}
        self._max_entries = max_entries

    def create(self, state: ResearchState) -> ResearchState:
        with self._lock:
            if len(self._states) >= self._max_entries:
                oldest_key = next(iter(self._states))
                self._states.pop(oldest_key, None)
                self._cancel_events.pop(oldest_key, None)
            self._states[state.research_id] = state
            self._cancel_events[state.research_id] = threading.Event()
            return state

    def get(self, research_id: str) -> ResearchState | None:
        with self._lock:
            return self._states.get(research_id)

    def get_cancel_event(self, research_id: str) -> threading.Event | None:
        with self._lock:
            return self._cancel_events.get(research_id)

    def cancel(self, research_id: str) -> bool:
        with self._lock:
            ev = self._cancel_events.get(research_id)
            state = self._states.get(research_id)
            if ev is None or state is None:
                return False
            ev.set()
            state.cancelled = True
            return True


_default_store = ResearchStateStore()


def get_state_store() -> ResearchStateStore:
    return _default_store
