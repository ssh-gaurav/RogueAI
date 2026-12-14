"""Concurrent, budget-enforced, cancellable DAG task execution engine."""

from __future__ import annotations

import asyncio
import threading
from typing import Awaitable, Callable

from research.evidence import EvidenceManager, normalize_url
from research.scheduler import TaskScheduler
from research.schemas import (
    ResearchEvent,
    ResearchState,
    ResearchTask,
    TaskStatus,
)
from tools import ToolRegistry, get_tool_registry

EventCallback = Callable[[ResearchEvent], Awaitable[None] | None]


async def _emit(callback: EventCallback | None, event: ResearchEvent) -> None:
    if callback is None:
        return
    res = callback(event)
    if asyncio.iscoroutine(res):
        await res


class ResearchExecutor:
    """Executes ready research tasks concurrently while enforcing budgets & cancellation."""

    def __init__(
        self,
        registry: ToolRegistry | None = None,
        evidence_manager: EvidenceManager | None = None,
    ):
        self._registry = registry or get_tool_registry()
        self._evidence = evidence_manager or EvidenceManager()

    async def execute_pending_dag(
        self,
        state: ResearchState,
        cancel_event: threading.Event | None = None,
        on_event: EventCallback | None = None,
    ) -> None:
        """Execute all currently pending tasks in the DAG respecting dependencies & concurrency."""
        TaskScheduler.validate_dag(state.tasks)
        semaphore = asyncio.Semaphore(state.budget.max_concurrency)

        while True:
            if self._is_cancelled(state, cancel_event):
                for t in state.tasks.values():
                    if t.status == TaskStatus.PENDING:
                        t.status = TaskStatus.CANCELLED
                return

            exhausted = state.resource_usage.is_budget_exhausted(state.budget)
            if exhausted:
                state.budget_exhausted_reason = exhausted
                for t in state.tasks.values():
                    if t.status == TaskStatus.PENDING:
                        t.status = TaskStatus.SKIPPED
                        t.error = f"Skipped: {exhausted}"
                return

            TaskScheduler.mark_blocked_tasks(state.tasks)
            ready = TaskScheduler.get_ready_tasks(state.tasks)
            if not ready:
                return

            # Respect remaining task budget in this batch
            remaining_task_slots = max(0, state.budget.max_tasks - state.resource_usage.tasks_executed)
            if remaining_task_slots == 0:
                state.budget_exhausted_reason = f"Maximum task budget ({state.budget.max_tasks}) reached"
                continue

            batch = ready[:remaining_task_slots]
            coros = [
                self._run_single_task(task, state, semaphore, cancel_event, on_event)
                for task in batch
            ]
            await asyncio.gather(*coros)

    async def _run_single_task(
        self,
        task: ResearchTask,
        state: ResearchState,
        semaphore: asyncio.Semaphore,
        cancel_event: threading.Event | None,
        on_event: EventCallback | None,
    ) -> None:
        async with semaphore:
            if self._is_cancelled(state, cancel_event):
                task.status = TaskStatus.CANCELLED
                return

            exhausted = state.resource_usage.is_budget_exhausted(state.budget)
            if exhausted:
                state.budget_exhausted_reason = exhausted
                task.status = TaskStatus.SKIPPED
                task.error = exhausted
                return

            task.status = TaskStatus.RUNNING
            state.resource_usage.tasks_executed += 1
            await _emit(
                on_event,
                ResearchEvent(
                    event="research.task.started",
                    research_id=state.research_id,
                    summary=f"Starting task '{task.title}'",
                    data={"task_id": task.id, "title": task.title, "tool": task.tool},
                ),
            )

            try:
                discovered_urls: list[str] = []
                if task.tool == "scrape_url":
                    await self._execute_scrape_task(task, state, cancel_event)
                else:
                    discovered_urls = await self._execute_search_task(
                        task, state, cancel_event, on_event
                    )
                    await self._scrape_top_discovered(
                        task, state, discovered_urls, cancel_event
                    )

                if self._is_cancelled(state, cancel_event):
                    task.status = TaskStatus.CANCELLED
                    return

                task.status = TaskStatus.COMPLETED
                task.result_summary = (
                    f"Completed '{task.title}' ({len(discovered_urls)} URLs processed)"
                )
                await _emit(
                    on_event,
                    ResearchEvent(
                        event="research.task.completed",
                        research_id=state.research_id,
                        summary=task.result_summary,
                        data={"task_id": task.id, "title": task.title},
                    ),
                )
            except Exception as exc:
                task.status = TaskStatus.FAILED
                task.error = str(exc)
                state.errors.append(f"Task {task.id} failed: {exc}")
                await _emit(
                    on_event,
                    ResearchEvent(
                        event="research.task.failed",
                        research_id=state.research_id,
                        summary=f"Task '{task.title}' failed: {exc}",
                        data={"task_id": task.id, "error": str(exc)},
                    ),
                )

    async def _execute_search_task(
        self,
        task: ResearchTask,
        state: ResearchState,
        cancel_event: threading.Event | None,
        on_event: EventCallback | None,
    ) -> list[str]:
        discovered_urls: list[str] = []
        for query in task.search_queries:
            if self._is_cancelled(state, cancel_event):
                break
            if state.resource_usage.search_calls >= state.budget.max_search_calls:
                state.budget_exhausted_reason = (
                    f"Maximum search call budget ({state.budget.max_search_calls}) reached"
                )
                break
            if self._evidence.is_duplicate_query(state, query):
                continue

            self._evidence.record_query(state, query)
            state.resource_usage.search_calls += 1

            results = await self._call_tool_with_retry(
                "web_search", query, state.budget.task_timeout_seconds, state.budget.max_retries
            )
            if not isinstance(results, list):
                continue

            for item in results:
                url = str(item.get("url", "")).strip()
                title = item.get("title")
                snippet = item.get("snippet", "")
                provider = item.get("provider", "web")
                ev, meta, is_new = self._evidence.add_evidence(
                    state=state,
                    task_id=task.id,
                    query=query,
                    url=url,
                    title=title,
                    excerpt=snippet,
                    provider=provider,
                    is_scraped_fulltext=False,
                )
                if ev:
                    state.resource_usage.add_tokens_from_text(ev.excerpt)
                    discovered_urls.append(ev.source_url)
                if is_new and meta:
                    await _emit(
                        on_event,
                        ResearchEvent(
                            event="research.source.discovered",
                            research_id=state.research_id,
                            summary=f"Discovered source: {meta.title or meta.domain}",
                            data={"url": meta.url, "domain": meta.domain, "credibility": meta.credibility_score},
                        ),
                    )
        return discovered_urls

    async def _execute_scrape_task(
        self,
        task: ResearchTask,
        state: ResearchState,
        cancel_event: threading.Event | None,
    ) -> None:
        for target_url in task.search_queries:
            if self._is_cancelled(state, cancel_event):
                break
            content = await self._call_tool_with_retry(
                "scrape_url", target_url, state.budget.task_timeout_seconds, state.budget.max_retries
            )
            state.resource_usage.scrape_calls += 1
            if isinstance(content, str) and content and not content.startswith(("Error ", "Blocked ")):
                ev, _, _ = self._evidence.add_evidence(
                    state=state,
                    task_id=task.id,
                    query=target_url,
                    url=target_url,
                    title=None,
                    excerpt=content[:3500],
                    provider="scrape",
                    is_scraped_fulltext=True,
                )
                if ev:
                    state.resource_usage.add_tokens_from_text(ev.excerpt)

    async def _scrape_top_discovered(
        self,
        task: ResearchTask,
        state: ResearchState,
        urls: list[str],
        cancel_event: threading.Event | None,
    ) -> None:
        limit = state.budget.scrape_top_sources
        if limit <= 0 or not urls:
            return
        scraped_so_far = {
            normalize_url(ev.source_url)
            for ev in state.evidence
            if ev.is_scraped_fulltext
        }
        count = 0
        for url in urls:
            if count >= limit or self._is_cancelled(state, cancel_event):
                break
            if state.resource_usage.is_time_exceeded(state.budget):
                break
            if normalize_url(url) in scraped_so_far:
                continue
            scraped_so_far.add(normalize_url(url))
            count += 1
            state.resource_usage.scrape_calls += 1
            try:
                content = await self._call_tool_with_retry(
                    "scrape_url", url, state.budget.task_timeout_seconds, 0
                )
                if isinstance(content, str) and content and not content.startswith(("Error ", "Blocked ")):
                    ev, _, _ = self._evidence.add_evidence(
                        state=state,
                        task_id=task.id,
                        query=task.search_queries[0] if task.search_queries else url,
                        url=url,
                        title=None,
                        excerpt=content[:3500],
                        provider="scrape",
                        is_scraped_fulltext=True,
                    )
                    if ev:
                        state.resource_usage.add_tokens_from_text(ev.excerpt)
            except Exception:
                # Scraping failure is non-fatal; search snippets remain available
                continue

    async def _call_tool_with_retry(
        self,
        tool_name: str,
        argument: str,
        timeout_seconds: float,
        max_retries: int,
    ):
        last_exc: Exception | None = None
        for attempt in range(max_retries + 1):
            try:
                return await asyncio.wait_for(
                    asyncio.to_thread(self._registry.execute, tool_name, argument),
                    timeout=timeout_seconds,
                )
            except Exception as exc:
                last_exc = exc
                if attempt < max_retries:
                    await asyncio.sleep(0.3 * (attempt + 1))
        if last_exc:
            raise last_exc
        return None

    @staticmethod
    def _is_cancelled(state: ResearchState, cancel_event: threading.Event | None) -> bool:
        return state.cancelled or (cancel_event is not None and cancel_event.is_set())
