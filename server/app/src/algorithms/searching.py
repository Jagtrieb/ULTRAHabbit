from src.algorithms.sorting import merge_sort
from src.schemas.sync_changes import SyncedTask


def LS_tasks(tasks: list[SyncedTask], query: str | None = None):
    if query is None:
        return tasks
    result: list[SyncedTask] = []
    for task in tasks:
        if query.lower() in task.title.lower():
            result.append(task)
    return result


def BinarySearch_tasks(tasks: list[SyncedTask], query: str | None = None) -> list[SyncedTask]:
    query = (query or "").strip().casefold()
    if not query:
        return tasks

    index = []
    for task in tasks:
        words = set(task.title.casefold().split())
        for word in words:
            index.append((word, task))
    index = merge_sort(index, key=lambda pair: pair[0])

    left, right = 0, len(index)
    while left < right:
        mid = (left + right) // 2
        if index[mid][0] < query:
            left = mid + 1
        else:
            right = mid

    result = []
    while left < len(index) and index[left][0] == query:
        result.append(index[left][1])
        left += 1
    return result
