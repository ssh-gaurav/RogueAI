"""Main orchestrator coordinating the adaptive research feedback loop."""

from __future__ import annotations

import asyncio
import threading

from research.evaluator import ResearchEvaluator
from research.executor import EventCallback, ResearchExecutor, _emit
from research.planner import Replanner, ResearchPlanner
from research.scheduler import TaskScheduler
from research.schemas import (
    BudgetConfig,
    ResearchEvent,
    ResearchMode,
    ResearchState,
    ResearchStateStore,
    ResearchStatus,
    get_state_store,
)
from research.synthesizer import ResponseSynthesizer


class ResearchOrchestrator:
    """Coordinates Intent -> Plan -> Execute -> Evaluate -> Replan/Synthesize."""

    def __init__(
        self,
        planner: ResearchPlanner | None = None,
        replanner: Replanner | None = None,
        executor: ResearchExecutor | None = None,
        evaluator: ResearchEvaluator | None = None,
        synthesizer: ResponseSynthesizer | None = None,
        store: ResearchStateStore | None = None,
    ):
        self._planner = planner or ResearchPlanner()
        self._replanner = replanner or Replanner()
        self._executor = executor or ResearchExecutor()
        self._evaluator = evaluator or ResearchEvaluator()
        self._synthesizer = synthesizer or ResponseSynthesizer()
        self._store = store or get_state_store()

    async def run(
        self,
        query: str,
        mode: ResearchMode | str = ResearchMode.DEEP,
        budget: BudgetConfig | None = None,
        on_event: EventCallback | None = None,
        research_id: str | None = None,
    ) -> ResearchState:
        """Run the adaptive research loop and return the final ResearchState."""
        resolved_mode = ResearchMode(mode) if isinstance(mode, str) else mode
        resolved_budget = budget or BudgetConfig.for_mode(resolved_mode)

        state = ResearchState(
            original_query=query.strip(),
            mode=resolved_mode,
            budget=resolved_budget,
            status=ResearchStatus.CREATED,
        )
        if research_id:
            state.research_id = research_id

        self._store.create(state)
        cancel_event = self._store.get_cancel_event(state.research_id)

        try:
            await _emit(
                on_event,
                ResearchEvent(
                    event="research.started",
                    research_id=state.research_id,
                    summary=f"Started {resolved_mode.value} research for '{state.original_query}'",
                    data={"mode": resolved_mode.value, "query": state.original_query},
                ),
            )

            # 1. Intent Analysis
            state.status = ResearchStatus.PLANNING
            intent = await asyncio.to_thread(self._planner.analyze_intent, state.original_query)
            state.intent = intent
            state.objectives = [intent.objective]

            # Bypass heavy research pipeline for simple conversational queries
            if not intent.is_research_query:
                state.status = ResearchStatus.SYNTHESIZING
                await _emit(
                    on_event,
                    ResearchEvent(
                        event="research.synthesis.started",
                        research_id=state.research_id,
                        summary="Responding directly to conversational query",
                    ),
                )
                state.report = await asyncio.to_thread(
                    self._synthesizer.synthesize_conversational, state.original_query
                )
                state.status = ResearchStatus.COMPLETED
                self._store.save(state)
                await _emit(
                    on_event,
                    ResearchEvent(
                        event="research.completed",
                        research_id=state.research_id,
                        summary="Conversational response completed",
                        data={"bypassed_research": True},
                    ),
                )
                return state

            # 2. Initial Research Plan
            plan = await asyncio.to_thread(
                self._planner.create_plan,
                state.original_query,
                intent,
                resolved_mode,
                resolved_budget,
            )
            state.plan = plan
            state.objectives = plan.success_criteria or [intent.objective]
            for task in plan.tasks:
                state.tasks[task.id] = task

            TaskScheduler.validate_dag(state.tasks)
            self._store.save(state)

            await _emit(
                on_event,
                ResearchEvent(
                    event="research.plan.created",
                    research_id=state.research_id,
                    summary=f"Created research plan with {len(plan.tasks)} tasks",
                    data={
                        "objective": plan.objective,
                        "task_count": len(plan.tasks),
                        "tasks": [{"id": t.id, "title": t.title, "deps": t.dependencies} for t in plan.tasks],
                    },
                ),
            )

            # 3. Adaptive Execution -> Evaluation -> Replanning Loop
            while state.iterations < resolved_budget.max_iterations:
                if self._is_cancelled(state, cancel_event):
                    return await self._handle_cancelled(state, on_event)

                state.iterations += 1
                state.resource_usage.iterations_completed = state.iterations
                state.status = ResearchStatus.EXECUTING

                await self._executor.execute_pending_dag(
                    state=state,
                    cancel_event=cancel_event,
                    on_event=on_event,
                )

                if self._is_cancelled(state, cancel_event):
                    return await self._handle_cancelled(state, on_event)

                state.status = ResearchStatus.EVALUATING
                evaluation = await asyncio.to_thread(self._evaluator.evaluate, state)
                state.knowledge_gaps = evaluation.knowledge_gaps
                state.contradictions = evaluation.contradictions
                self._store.save(state)

                await _emit(
                    on_event,
                    ResearchEvent(
                        event="research.evaluation.completed",
                        research_id=state.research_id,
                        summary=(
                            f"Iteration {state.iterations} evaluation: "
                            f"confidence={evaluation.confidence_score:.2f}, "
                            f"gaps={len(evaluation.knowledge_gaps)}"
                        ),
                        data={
                            "iteration": state.iterations,
                            "objectives_satisfied": evaluation.objectives_satisfied,
                            "confidence": evaluation.confidence_score,
                            "gaps": evaluation.knowledge_gaps,
                            "should_replan": evaluation.should_replan,
                        },
                    ),
                )

                if not evaluation.should_replan or evaluation.objectives_satisfied:
                    break

                if state.resource_usage.is_budget_exhausted(resolved_budget):
                    break

                # Replan for remaining gaps
                new_tasks = await asyncio.to_thread(
                    self._replanner.replan,
                    state,
                    evaluation.knowledge_gaps,
                    evaluation.contradictions,
                )
                if not new_tasks:
                    break

                for nt in new_tasks:
                    state.tasks[nt.id] = nt
                TaskScheduler.validate_dag(state.tasks)

                await _emit(
                    on_event,
                    ResearchEvent(
                        event="research.plan.updated",
                        research_id=state.research_id,
                        summary=f"Added {len(new_tasks)} follow-up research tasks",
                        data={"added_tasks": [{"id": t.id, "title": t.title} for t in new_tasks]},
                    ),
                )

            if self._is_cancelled(state, cancel_event):
                return await self._handle_cancelled(state, on_event)

            # 4. Final Synthesis
            state.status = ResearchStatus.SYNTHESIZING
            await _emit(
                on_event,
                ResearchEvent(
                    event="research.synthesis.started",
                    research_id=state.research_id,
                    summary=f"Synthesizing report from {len(state.sources)} sources",
                    data={"sources_count": len(state.sources), "evidence_count": len(state.evidence)},
                ),
            )

            state.report = await asyncio.to_thread(self._synthesizer.synthesize_report, state)
            state.status = ResearchStatus.COMPLETED
            self._store.save(state)

            await _emit(
                on_event,
                ResearchEvent(
                    event="research.completed",
                    research_id=state.research_id,
                    summary="Research completed successfully",
                    data={
                        "sources_count": len(state.sources),
                        "elapsed_seconds": round(state.resource_usage.elapsed_seconds(), 2),
                    },
                ),
            )
            return state

        except Exception as exc:
            state.status = ResearchStatus.FAILED
            state.errors.append(str(exc))
            self._store.save(state)
            await _emit(
                on_event,
                ResearchEvent(
                    event="research.failed",
                    research_id=state.research_id,
                    summary=f"Research failed: {exc}",
                    data={"error": str(exc)},
                ),
            )
            raise

    @staticmethod
    def _is_cancelled(state: ResearchState, cancel_event: threading.Event | None) -> bool:
        return state.cancelled or (cancel_event is not None and cancel_event.is_set())

    async def _handle_cancelled(
        self,
        state: ResearchState,
        on_event: EventCallback | None,
    ) -> ResearchState:
        state.status = ResearchStatus.CANCELLED
        self._store.save(state)
        await _emit(
            on_event,
            ResearchEvent(
                event="research.cancelled",
                research_id=state.research_id,
                summary="Research cancelled by request",
            ),
        )
        return state
