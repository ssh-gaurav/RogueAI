"""Intent analysis, structured research planning, and adaptive replanning."""

from __future__ import annotations

from typing import Callable

from agents import invoke_structured
from research.schemas import (
    BudgetConfig,
    IntentAnalysis,
    ReplanOutput,
    ResearchMode,
    ResearchPlan,
    ResearchState,
    ResearchTask,
)
from tools import ToolRegistry, get_tool_registry


class ResearchPlanner:
    """Converts user queries into structured, validated research plans."""

    def __init__(
        self,
        llm_invoker: Callable | None = None,
        registry: ToolRegistry | None = None,
    ):
        self._invoke = llm_invoker or invoke_structured
        self._registry = registry or get_tool_registry()

    def analyze_intent(self, query: str) -> IntentAnalysis:
        """Classify whether a query is conversational or requires research."""
        clean = " ".join(query.strip().split())
        messages = [
            (
                "system",
                "You are a research intent analyzer. Classify whether the user query "
                "requires web research or is simple conversational chat (greetings, "
                "thanks, identity questions, trivial arithmetic). Extract objective, "
                "scope, constraints, complexity, and recommended research mode.",
            ),
            ("human", f"User query: {clean}"),
        ]
        try:
            return self._invoke(IntentAnalysis, messages)
        except Exception:
            # Safe deterministic fallback if structured LLM call fails
            words = clean.lower().split()
            is_greeting = len(words) <= 3 and any(
                w in ("hi", "hello", "hey", "thanks", "thank", "bye") for w in words
            )
            return IntentAnalysis(
                is_research_query=not is_greeting,
                objective=clean,
                scope="general",
                constraints=[],
                complexity="simple" if len(words) <= 5 else "moderate",
                recommended_mode=ResearchMode.QUICK if len(words) <= 5 else ResearchMode.DEEP,
            )

    def create_plan(
        self,
        query: str,
        intent: IntentAnalysis,
        mode: ResearchMode,
        budget: BudgetConfig,
    ) -> ResearchPlan:
        """Generate a validated DAG research plan bounded by mode and budget."""
        tools_desc = self._registry.describe_tools()
        max_initial_tasks = max(1, min(budget.max_tasks, 2 if mode == ResearchMode.QUICK else 5))

        messages = [
            (
                "system",
                "You are a senior research planner. Decompose the research objective into "
                "a minimal, non-redundant DAG of research tasks.\n"
                f"Available tools:\n{tools_desc}\n\n"
                f"Rules:\n"
                f"- Produce between 1 and {max_initial_tasks} tasks.\n"
                f"- Use unique short IDs like 't1', 't2', etc.\n"
                f"- Only add dependencies when a task genuinely requires prior findings.\n"
                f"- Maximize independent parallel tasks where possible.\n"
                f"- Each task must include 1-2 targeted search queries.\n"
                f"- Only select tools from: {', '.join(self._registry.list_tools())}.",
            ),
            (
                "human",
                f"Query: {query}\n"
                f"Objective: {intent.objective}\n"
                f"Scope: {intent.scope}\n"
                f"Constraints: {', '.join(intent.constraints) or 'None'}\n"
                f"Mode: {mode.value}",
            ),
        ]

        try:
            plan = self._invoke(ResearchPlan, messages)
            return self._sanitize_plan(plan, max_initial_tasks, query)
        except Exception:
            return self._fallback_plan(query, intent, max_initial_tasks)

    def _sanitize_plan(
        self,
        plan: ResearchPlan,
        max_tasks: int,
        query: str,
    ) -> ResearchPlan:
        """Enforce tool allowlist, task count limits, and non-empty queries."""
        sanitized_tasks: list[ResearchTask] = []
        seen_ids: set[str] = set()

        for idx, task in enumerate(plan.tasks[:max_tasks], start=1):
            tid = task.id if task.id not in seen_ids else f"t{idx}"
            seen_ids.add(tid)
            tool_name = task.tool if self._registry.is_allowed(task.tool) else "web_search"
            queries = [q.strip() for q in task.search_queries if q.strip()][:3]
            if not queries:
                queries = [f"{query} {task.title}".strip()]
            sanitized_tasks.append(
                ResearchTask(
                    id=tid,
                    title=task.title.strip() or f"Research Task {idx}",
                    description=task.description.strip() or query,
                    search_queries=queries,
                    tool=tool_name,  # type: ignore[arg-type]
                    priority=task.priority,
                    dependencies=list(dict.fromkeys(task.dependencies)),
                )
            )

        if not sanitized_tasks:
            return self._fallback_plan(query, None, max_tasks)

        valid_ids = {t.id for t in sanitized_tasks}
        for t in sanitized_tasks:
            t.dependencies = [d for d in t.dependencies if d in valid_ids and d != t.id]

        return ResearchPlan(
            objective=plan.objective.strip() or query,
            success_criteria=plan.success_criteria or [f"Provide evidence-backed answer for: {query}"],
            tasks=sanitized_tasks,
            rationale=plan.rationale,
        )

    def _fallback_plan(
        self,
        query: str,
        intent: IntentAnalysis | None,
        max_tasks: int,
    ) -> ResearchPlan:
        tasks = [
            ResearchTask(
                id="t1",
                title="Core Overview & Facts",
                description=f"Gather foundational facts and recent developments on: {query}",
                search_queries=[query],
                tool="web_search",
                priority=1,
                dependencies=[],
            )
        ]
        if max_tasks >= 2:
            tasks.append(
                ResearchTask(
                    id="t2",
                    title="Evidence & Perspectives",
                    description=f"Find supporting data, challenges, and expert analysis for: {query}",
                    search_queries=[f"{query} analysis challenges evidence"],
                    tool="web_search",
                    priority=2,
                    dependencies=[],
                )
            )
        return ResearchPlan(
            objective=intent.objective if intent else query,
            success_criteria=[f"Answer '{query}' with cited evidence"],
            tasks=tasks,
            rationale="Fallback deterministic plan",
        )


class Replanner:
    """Generates targeted follow-up tasks to close identified knowledge gaps."""

    def __init__(
        self,
        llm_invoker: Callable | None = None,
        registry: ToolRegistry | None = None,
    ):
        self._invoke = llm_invoker or invoke_structured
        self._registry = registry or get_tool_registry()

    def replan(
        self,
        state: ResearchState,
        gaps: list[str],
        contradictions: list[str],
    ) -> list[ResearchTask]:
        """Create non-redundant follow-up tasks bounded by remaining task budget."""
        remaining_tasks = state.budget.max_tasks - len(state.tasks)
        if remaining_tasks <= 0:
            return []

        max_new = min(remaining_tasks, 3)
        completed_titles = [
            f"{t.id}: {t.title}" for t in state.tasks.values()
        ]
        messages = [
            (
                "system",
                "You are an adaptive research replanner. Generate targeted follow-up "
                "tasks ONLY for the unresolved knowledge gaps or contradictions. "
                "Do NOT repeat already-executed queries or completed tasks.\n"
                f"Generate at most {max_new} new tasks.",
            ),
            (
                "human",
                f"Original query: {state.original_query}\n"
                f"Existing tasks: {', '.join(completed_titles)}\n"
                f"Already executed queries: {', '.join(sorted(state.executed_queries))}\n"
                f"Knowledge gaps: {'; '.join(gaps) or 'None'}\n"
                f"Contradictions to resolve: {'; '.join(contradictions) or 'None'}",
            ),
        ]

        existing_ids = set(state.tasks.keys())
        new_tasks: list[ResearchTask] = []

        try:
            output: ReplanOutput = self._invoke(ReplanOutput, messages)
            candidates = output.tasks[:max_new]
        except Exception:
            candidates = [
                ResearchTask(
                    id=f"gap_{state.iterations + 1}_{i + 1}",
                    title=f"Investigate: {gap[:60]}",
                    description=gap,
                    search_queries=[f"{state.original_query} {gap}".strip()[:200]],
                    tool="web_search",
                    priority=1,
                    dependencies=[],
                )
                for i, gap in enumerate((gaps + contradictions)[:max_new])
            ]

        counter = len(state.tasks) + 1
        for task in candidates:
            tid = task.id.strip()
            if not tid or tid in existing_ids:
                tid = f"t{counter}"
                while tid in existing_ids:
                    counter += 1
                    tid = f"t{counter}"
            existing_ids.add(tid)
            counter += 1

            # Filter out already executed queries
            fresh_queries = [
                q.strip()
                for q in task.search_queries
                if q.strip() and q.strip().lower() not in state.executed_queries
            ]
            if not fresh_queries:
                continue

            tool_name = task.tool if self._registry.is_allowed(task.tool) else "web_search"
            new_tasks.append(
                ResearchTask(
                    id=tid,
                    title=task.title.strip() or f"Follow-up {tid}",
                    description=task.description.strip() or "Close knowledge gap",
                    search_queries=fresh_queries[:2],
                    tool=tool_name,  # type: ignore[arg-type]
                    priority=task.priority,
                    dependencies=[d for d in task.dependencies if d in state.tasks],
                )
            )

        return new_tasks[:max_new]
