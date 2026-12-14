"""DAG validation, cycle detection, and priority-aware task scheduling."""

from __future__ import annotations

from collections import deque

from research.schemas import ResearchTask, TaskStatus


class CircularDependencyError(ValueError):
    """Raised when a research task graph contains a dependency cycle."""


class InvalidDependencyError(ValueError):
    """Raised when a task references a non-existent or self dependency."""


class TaskScheduler:
    """Validates task DAGs and yields ready tasks in dependency + priority order."""

    @staticmethod
    def validate_dag(tasks: dict[str, ResearchTask] | list[ResearchTask]) -> list[str]:
        """Validate all dependencies and return a topological ordering.

        Raises InvalidDependencyError for unknown/self dependencies and
        CircularDependencyError if any cycle exists.
        """
        task_map = (
            {t.id: t for t in tasks} if isinstance(tasks, list) else dict(tasks)
        )
        in_degree: dict[str, int] = {tid: 0 for tid in task_map}
        dependents: dict[str, list[str]] = {tid: [] for tid in task_map}

        for tid, task in task_map.items():
            for dep in task.dependencies:
                if dep == tid:
                    raise InvalidDependencyError(f"Task '{tid}' cannot depend on itself")
                if dep not in task_map:
                    raise InvalidDependencyError(
                        f"Task '{tid}' depends on unknown task '{dep}'"
                    )
                in_degree[tid] += 1
                dependents[dep].append(tid)

        queue = deque(
            sorted(
                (tid for tid, deg in in_degree.items() if deg == 0),
                key=lambda k: task_map[k].priority,
            )
        )
        order: list[str] = []

        while queue:
            current = queue.popleft()
            order.append(current)
            newly_ready: list[str] = []
            for nxt in dependents[current]:
                in_degree[nxt] -= 1
                if in_degree[nxt] == 0:
                    newly_ready.append(nxt)
            if newly_ready:
                newly_ready.sort(key=lambda k: task_map[k].priority)
                queue.extend(newly_ready)

        if len(order) != len(task_map):
            cycle_nodes = sorted(tid for tid, deg in in_degree.items() if deg > 0)
            raise CircularDependencyError(
                f"Circular dependency detected among tasks: {', '.join(cycle_nodes)}"
            )

        return order

    @staticmethod
    def get_ready_tasks(tasks: dict[str, ResearchTask]) -> list[ResearchTask]:
        """Return pending tasks whose dependencies are all completed, sorted by priority."""
        ready: list[ResearchTask] = []
        for task in tasks.values():
            if task.status != TaskStatus.PENDING:
                continue
            deps_satisfied = all(
                tasks.get(dep) is not None and tasks[dep].status == TaskStatus.COMPLETED
                for dep in task.dependencies
            )
            if deps_satisfied:
                ready.append(task)
        ready.sort(key=lambda t: (t.priority, t.id))
        return ready

    @staticmethod
    def mark_blocked_tasks(tasks: dict[str, ResearchTask]) -> list[str]:
        """Mark pending tasks whose dependencies failed/cancelled/skipped as skipped."""
        skipped: list[str] = []
        changed = True
        while changed:
            changed = False
            for task in tasks.values():
                if task.status != TaskStatus.PENDING:
                    continue
                for dep_id in task.dependencies:
                    dep = tasks.get(dep_id)
                    if dep and dep.status in (
                        TaskStatus.FAILED,
                        TaskStatus.SKIPPED,
                        TaskStatus.CANCELLED,
                    ):
                        task.status = TaskStatus.SKIPPED
                        task.error = f"Skipped because dependency '{dep_id}' did not complete"
                        skipped.append(task.id)
                        changed = True
                        break
        return skipped
