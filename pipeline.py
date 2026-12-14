"""Research pipeline entrypoint bridging RogueAI API and Adaptive Research Engine."""

from __future__ import annotations

import asyncio
import os
import re
from typing import Any

from research.orchestrator import ResearchOrchestrator
from research.schemas import BudgetConfig, ResearchMode, ResearchState


URL_PATTERN = re.compile(r"https?://[^\s\])}>\"']+", re.IGNORECASE)


async def run_adaptive_research(
    topic: str,
    mode: ResearchMode | str = ResearchMode.DEEP,
    budget: BudgetConfig | dict[str, Any] | None = None,
    on_event=None,
    research_id: str | None = None,
) -> ResearchState:
    """Execute the asynchronous adaptive research orchestrator."""
    resolved_budget = (
        BudgetConfig.model_validate(budget) if isinstance(budget, dict) else budget
    )
    orchestrator = ResearchOrchestrator()
    return await orchestrator.run(
        query=topic,
        mode=mode,
        budget=resolved_budget,
        on_event=on_event,
        research_id=research_id,
    )


def state_to_pipeline_dict(state: ResearchState) -> dict[str, Any]:
    """Convert ResearchState into the dictionary shape expected by normalize_pipeline_result."""
    search_lines = [
        f"Title: {s.title or 'N/A'}\nURL: {s.url}"
        for s in state.sources.values()
    ]
    scraped_lines = [
        ev.excerpt for ev in state.evidence if ev.is_scraped_fulltext
    ]

    feedback = state.feedback
    if not feedback and os.getenv("ENABLE_RESEARCH_CRITIC", "false").lower() == "true" and state.report:
        try:
            from agents import get_critic_chain

            feedback = get_critic_chain().invoke({"report": state.report})
        except Exception:
            feedback = "Critic review skipped."
    elif not feedback:
        feedback = (
            f"Adaptive {state.mode.value} research completed in {state.iterations} "
            f"iteration(s) across {len(state.sources)} source(s)."
        )

    return {
        "research_id": state.research_id,
        "mode": state.mode.value,
        "status": state.status.value,
        "report": state.report,
        "feedback": feedback,
        "search_results": "\n-----\n".join(search_lines),
        "scraped_content": "\n\n".join(scraped_lines),
        "sources_metadata": [s.model_dump() for s in state.sources.values()],
        "iterations": state.iterations,
        "knowledge_gaps": state.knowledge_gaps,
        "resource_usage": state.resource_usage.model_dump(),
    }


def run_research_pipeline(
    topic: str,
    mode: str = "deep",
    budget: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Synchronous wrapper around the adaptive research pipeline."""
    state = asyncio.run(run_adaptive_research(topic=topic, mode=mode, budget=budget))
    return state_to_pipeline_dict(state)


if __name__ == "__main__":
    topic_input = input("\n Enter a research topic : ")
    result = run_research_pipeline(topic_input)
    print(result.get("report", ""))
