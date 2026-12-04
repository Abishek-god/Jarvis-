"""Small in-process task ledger for observe/act/verify workflows."""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import uuid4

@dataclass
class Task:
    task_id: str
    goal: str
    steps: list[dict]
    created_at: str
    status: str = "planned"

_tasks: dict[str, Task] = {}

def create_plan(goal: str, steps: list[str]) -> dict:
    if not goal.strip() or len(goal) > 1000:
        raise ValueError("Provide a concise task goal.")
    if not steps or len(steps) > 12 or any(not isinstance(s, str) or not s.strip() or len(s) > 300 for s in steps):
        raise ValueError("A plan must contain 1–12 concise steps.")
    task = Task(str(uuid4()), goal, [{"description": s, "status": "pending", "result": None} for s in steps],
                datetime.now(timezone.utc).isoformat())
    _tasks[task.task_id] = task
    return get_plan(task.task_id)

def update_step(task_id: str, step_number: int, status: str, result: str = "") -> dict:
    if status not in {"completed", "blocked", "failed"}:
        raise ValueError("Step status must be completed, blocked, or failed.")
    task = _tasks.get(task_id)
    if task is None or not 1 <= step_number <= len(task.steps):
        raise ValueError("Unknown task or step.")
    step = task.steps[step_number - 1]
    step.update(status=status, result=result[:1000])
    task.status = "blocked" if status == "blocked" else ("completed" if all(s["status"] == "completed" for s in task.steps) else "in_progress")
    return get_plan(task_id)

def get_plan(task_id: str) -> dict:
    task = _tasks.get(task_id)
    if task is None:
        raise ValueError("Unknown task ID.")
    return {"task_id": task.task_id, "goal": task.goal, "status": task.status,
            "created_at": task.created_at, "steps": task.steps}
