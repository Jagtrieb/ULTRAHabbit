import pytest

from src.algorithms.bst import top_by_bst
from src.algorithms.statistics import get_board_statistics, top_by_sort
from src.models.task import Task


def test_empty_board():
    stats = get_board_statistics([])
    assert stats.total == stats.completed == stats.uncompleted == 0
    assert stats.completion_rate == 0
    assert stats.priority_distribution == {0: 0, 1: 0, 2: 0, 3: 0}
    assert top_by_sort([], 5) == top_by_bst([], 5) == []


def test_statistics():
    tasks = [Task(priority=2, status=True), Task(priority=2, status=False), Task(priority=0, status=False)]
    stats = get_board_statistics(tasks)
    assert (stats.total, stats.completed, stats.uncompleted) == (3, 1, 2)
    assert stats.completion_rate == 33.33
    assert stats.priority_distribution == {0: 1, 1: 0, 2: 2, 3: 0}


def test_legacy_priority_is_counted_separately():
    stats = get_board_statistics([Task(priority=5, status=False)])
    assert stats.priority_distribution == {0: 0, 1: 0, 2: 0, 3: 0, 5: 1}


@pytest.mark.parametrize("top", [top_by_sort, top_by_bst])
@pytest.mark.parametrize("n", [1, 3, 6, 10])
def test_top_preserves_order_for_equal_priorities(top, n):
    tasks = [Task(priority=p) for p in [2, 1, 3, 0, 3, 2]]
    original = tasks.copy()
    expected = [tasks[i] for i in [2, 4, 0, 5, 1, 3]]
    assert top(tasks, n) == expected[:n]
    assert tasks == original
