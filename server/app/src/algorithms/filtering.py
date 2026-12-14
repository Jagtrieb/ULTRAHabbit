from zoneinfo import ZoneInfo

from src.schemas.sync_changes import SyncedTask
from src.schemas.task_filter import TaskFilter


def filter_tasks(tasks: list[SyncedTask], criteria: TaskFilter, timezone: str = "UTC") -> list[SyncedTask]:
    result = []
    selected_tags = set(criteria.tag_ids)
    zone = ZoneInfo(timezone)
    for task in tasks:
        if criteria.status is not None and criteria.status != task.status:
            continue
        if criteria.priorities and task.priority not in criteria.priorities:
            continue
        if selected_tags and selected_tags.isdisjoint(task.tag_ids):
            continue
        if criteria.deadline_from or criteria.deadline_to:
            if task.deadline is None:
                continue
            day = task.deadline.astimezone(zone).date()
            if criteria.deadline_from and day < criteria.deadline_from:
                continue
            if criteria.deadline_to and day > criteria.deadline_to:
                continue
        result.append(task)
    return result
