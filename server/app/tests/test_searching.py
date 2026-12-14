from src.algorithms.searching import BinarySearch_tasks, LS_tasks
from src.models.task import Task


def test_word_search_ignores_case_and_edge_punctuation():
    tasks = [Task(title="Сдать отчёт, проверить «ОТЧЁТ»."), Task(title="Отчётность")]
    assert BinarySearch_tasks(tasks, "отчёт") == tasks[:1]
    assert BinarySearch_tasks(tasks, " «ОТЧЁТ!» ") == tasks[:1]
    assert LS_tasks(tasks, "ОТЧЁТ") == tasks


def test_word_search_preserves_hyphens():
    tasks = [Task(title="Сверить чек-лист — сегодня")]
    assert BinarySearch_tasks(tasks, "чек-лист") == tasks
    assert BinarySearch_tasks(tasks, "лист") == []
    assert BinarySearch_tasks(tasks, "—") == []
    assert BinarySearch_tasks(tasks, " ") == tasks
