from dataclasses import dataclass

from src.models.task import Task


@dataclass
class Node:
    priority: int
    tasks: list[Task]
    left: "Node | None" = None
    right: "Node | None" = None


def insert(root: Node | None, task: Task) -> Node:
    if root is None:
        return Node(task.priority, [task])
    if task.priority < root.priority:
        root.left = insert(root.left, task)
    elif task.priority > root.priority:
        root.right = insert(root.right, task)
    else:
        root.tasks.append(task)
    return root


def collect_top(root: Node | None, n: int, result: list[Task]) -> None:
    if root is None or len(result) >= n:
        return

    collect_top(root.right, n, result)
    for task in root.tasks:
        if len(result) >= n:
            return
        result.append(task)
    collect_top(root.left, n, result)


def top_by_bst(tasks: list[Task], n: int) -> list[Task]:
    root = None
    for task in tasks:
        root = insert(root, task)

    result = []
    collect_top(root, n, result)
    return result
