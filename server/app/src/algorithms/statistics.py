from src.algorithms.sorting import merge_sort
from src.models.task import Task
from src.schemas.statistics import StatisticsRead


def top_by_sort(tasks: list[Task], n: int) -> list[Task]:
    ordered = merge_sort(tasks, key=lambda task: task.priority, reverse=True)
    return ordered[:n]


def get_board_statistics(tasks: list[Task]) -> StatisticsRead:
    total = len(tasks)
    completed = 0
    priority_distribution = {i: 0 for i in range(4)}
    for task in tasks:
        if task.status:
            completed += 1
        priority = task.priority
        priority_distribution[priority] = priority_distribution.get(priority, 0) + 1

    return StatisticsRead(
        total=total,
        completed=completed,
        uncompleted=total - completed,
        completion_rate=round(completed / total * 100, 2) if total else 0,
        priority_distribution=priority_distribution
    )
