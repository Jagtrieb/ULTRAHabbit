from collections.abc import Callable
from typing import Any, TypeVar


T = TypeVar("T")
Key = Callable[[T], Any]


def _before(a: Any, b: Any, reverse: bool) -> bool:
    if a is None:
        return False
    if b is None:
        return True
    return a > b if reverse else a < b


def insertion_sort(items: list[T], key: Key[T], reverse: bool = False) -> list[T]:
    result = items.copy()
    keys = [key(item) for item in result]
    for i in range(1, len(result)):
        selected = result[i]
        selected_key = keys[i]
        j = i - 1
        while j >= 0 and _before(selected_key, keys[j], reverse):
            result[j + 1] = result[j]
            keys[j + 1] = keys[j]
            j -= 1
        result[j + 1] = selected
        keys[j + 1] = selected_key
    return result


def merge_sort(items: list[T], key: Key[T], reverse: bool = False) -> list[T]:
    if len(items) <= 1:
        return items.copy()

    mid = len(items) // 2
    left = merge_sort(items[:mid], key, reverse)
    right = merge_sort(items[mid:], key, reverse)
    return merge(left, right, key, reverse)


def merge(left: list[T], right: list[T], key: Key[T], reverse: bool = False) -> list[T]:
    result = []
    i = j = 0
    while i < len(left) and j < len(right):
        # Taking the left item on a tie preserves the original order.
        if _before(key(right[j]), key(left[i]), reverse):
            result.append(right[j])
            j += 1
        else:
            result.append(left[i])
            i += 1
    result.extend(left[i:])
    result.extend(right[j:])
    return result


def quick_hoare_sort(items: list[T], key: Key[T], reverse: bool = False) -> list[T]:
    result = items.copy()
    quicksort(result, key, reverse)
    return result


def hoare_partition(
    items: list[T], low: int, high: int, key: Key[T], reverse: bool = False
) -> int:
    pivot = key(items[(low + high) // 2])
    i = low - 1
    j = high + 1
    while True:
        i += 1
        while _before(key(items[i]), pivot, reverse):
            i += 1
        j -= 1
        while _before(pivot, key(items[j]), reverse):
            j -= 1

        if i >= j:
            return j
        items[i], items[j] = items[j], items[i]


def quicksort(
    items: list[T], key: Key[T], reverse: bool = False, low: int = 0, high: int | None = None
) -> None:
    if high is None:
        high = len(items) - 1

    while low < high:
        p = hoare_partition(items, low, high, key, reverse)
        if p - low < high - p:
            quicksort(items, key, reverse, low, p)
            low = p + 1
        else:
            quicksort(items, key, reverse, p + 1, high)
            high = p
