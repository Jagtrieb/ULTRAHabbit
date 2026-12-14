from src.algorithms.sorting import merge_sort
from src.models.task import Task
from src.schemas.statistics import StatisticsRead


def top_by_sort(tasks: list[Task], n: int) -> list[Task]:
    ordered = merge_sort(tasks, key=lambda task: task.priority, reverse=True)
    return ordered[:n]


def get_board_statistics(tasks: list[Task]) -> StatisticsRead:
    total = len(tasks)
    completed = 0
    uncompleted = 0
    completion_rate = 0.0
    priority_distribution = {i: 0 for i in range(4)}

    if total != 0:
        for task in tasks:
            if task.status:
                completed += 1
            priority_distribution[task.priority] += 1
        uncompleted = total - completed
        completion_rate = round(completed / total * 100, 2)

    return StatisticsRead(
        total=total,
        completed=completed,
        uncompleted=uncompleted,
        completion_rate=completion_rate,
        priority_distribution=priority_distribution
    )
