from string import punctuation

from src.algorithms.sorting import merge_sort
from src.schemas.sync_changes import SyncedTask


def LS_tasks(tasks: list[SyncedTask], query: str | None = None) -> list[SyncedTask]:
    query = (query or "").strip().casefold()
    if not query:
        return tasks
    return [task for task in tasks if query in task.title.casefold()]


def normalize_word(word: str) -> str:
    return word.strip(punctuation + "«»„“”‘’…—–").casefold()


def BinarySearch_tasks(tasks: list[SyncedTask], query: str | None = None) -> list[SyncedTask]:
    query = (query or "").strip()
    if not query:
        return tasks
    query = normalize_word(query)
    if not query:
        return []

    index = []
    for task in tasks:
        words = {normalize_word(word) for word in task.title.split()}
        for word in words:
            if word:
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
