from dataclasses import dataclass
from datetime import date

import pytest

from src.algorithms.sorting import insertion_sort, merge_sort, quick_hoare_sort, quicksort


@dataclass
class Task:
    priority: int
    deadline: date | None


@pytest.fixture(params=[insertion_sort, merge_sort, quick_hoare_sort])
def sort(request):
    return request.param


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("items", [[], [1], [3, 3, 3], [0, 1, 2, 1, 3, 0]])
def test_priorities(sort, items, reverse):
    tasks = [Task(value, None) for value in items]
    original = tasks.copy()
    result = sort(tasks, key=lambda task: task.priority, reverse=reverse)
    assert result is not tasks
    assert tasks == original
    assert [task.priority for task in result] == sorted(items, reverse=reverse)


@pytest.mark.parametrize("reverse", [False, True])
def test_missing_deadlines_stay_last(sort, reverse):
    early, late = date(2026, 12, 1), date(2026, 12, 31)
    tasks = [Task(2, None), Task(1, late), Task(0, None), Task(3, early)]
    result = sort(tasks, key=lambda task: task.deadline, reverse=reverse)
    expected = [late, early] if reverse else [early, late]
    assert [task.deadline for task in result] == [*expected, None, None]


@pytest.mark.parametrize("reverse", [False, True])
def test_search_index_compares_words_only(sort, reverse):
    index = [("отчёт", object()), ("Заказ", object()), ("отчёт", object())]
    result = sort(index, key=lambda pair: pair[0].casefold(), reverse=reverse)
    words = ["Заказ", "отчёт", "отчёт"]
    assert [word for word, _ in result] == (words[::-1] if reverse else words)
    assert set(result) == set(index)


def test_quicksort_respects_inclusive_bounds():
    items = [9, 1, 3, 2, 0]
    quicksort(items, key=lambda x: x, reverse=True, low=1, high=3)
    assert items == [9, 3, 2, 1, 0]
