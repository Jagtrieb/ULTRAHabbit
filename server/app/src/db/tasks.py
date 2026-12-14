from sqlalchemy import select
from sqlalchemy.orm import Session

from src.algorithms.dependencies import creates_cycle
from src.db.board_categories import get_board_category_by_id
from src.db.boards import list_tasks_by_board_id
from src.db.errors import DependencyError, SyncConflictError
from src.db.sync import (
    create_record, get_record, list_records, lock_owner, require_version,
    soft_delete_records, update_record,
)
from src.models import Task, TaskDependency
from src.schemas.task import SubtaskCreate, TaskCreate, TaskUpdate


def validate_dependencies(
    db: Session, owner_id: int, board_id: int, ids: list[int], task_id: int | None = None
) -> list[int]:
    if not ids:
        return []
    tasks = list_tasks_by_board_id(db, board_id, owner_id=owner_id)
    graph = {task.id: task.dependency_ids for task in tasks}
    if not set(ids).issubset(graph):
        raise DependencyError("Выберите задачу с этой доски.")
    if task_id is not None and creates_cycle(graph, task_id, ids):
        raise DependencyError("Эта зависимость создаёт цикл.")
    return sorted(set(ids))


def require_completed(db: Session, owner_id: int, ids: list[int]) -> None:
    if not ids:
        return
    title = db.scalar(select(Task.title).where(
        Task.user_id == owner_id, Task.id.in_(ids), Task.status.is_(False), Task.deleted_at.is_(None)
    ).limit(1))
    if title is not None:
        raise DependencyError(f"Сначала завершите задачу «{title}».")


def dependents(owner_id: int, task_id: int):
    return select(Task.title).join(TaskDependency, Task.id == TaskDependency.task_id).where(
        Task.user_id == owner_id, Task.deleted_at.is_(None), TaskDependency.depends_on_id == task_id
    )


def create_task(db: Session, owner_id: int, data: TaskCreate) -> tuple[Task, bool] | None:
    lock_owner(db, owner_id)
    category = get_board_category_by_id(db, data.category_id, owner_id=owner_id)
    if category is None:
        return None
    values = data.model_dump(exclude={"client_id"})
    values["dependency_ids"] = validate_dependencies(db, owner_id, category.board_id, data.dependency_ids)
    if data.status:
        require_completed(db, owner_id, data.dependency_ids)
    return create_record(db, Task, owner_id, data.client_id, values)


def get_task_by_id(db: Session, task_id: int, *, owner_id: int) -> Task | None:
    return get_record(db, Task, task_id, owner_id)


def create_subtask(
    db: Session, task_id: int, data: SubtaskCreate, *, owner_id: int, expected_usn: int
) -> tuple[Task, Task, bool] | None:
    lock_owner(db, owner_id)
    parent = get_task_by_id(db, task_id, owner_id=owner_id)
    if parent is None:
        return None
    if parent.status:
        raise DependencyError("Сначала снимите отметку о выполнении с основной задачи.")

    child, created = create_record(db, Task, owner_id, data.client_id, {
        "category_id": parent.category_id, "title": data.title, "position": 0,
    })
    if not created:
        if child.id not in parent.dependency_ids:
            raise SyncConflictError("Task client_id is already in use")
        return parent, child, False

    require_version(parent, expected_usn)
    # A new task has no dependencies, so linking it cannot create a cycle.
    update_record(db, parent, {"dependency_ids": [*parent.dependency_ids, child.id]})
    return parent, child, True


def list_tasks_by_user_id(
    db: Session, owner_id: int, *, since_usn: int | None = None
) -> list[Task]:
    return list_records(db, Task, owner_id, since_usn=since_usn)


def update_task(
    db: Session, task_id: int, data: TaskUpdate, *, owner_id: int, expected_usn: int | None = None
) -> Task | None:
    lock_owner(db, owner_id)
    task = get_task_by_id(db, task_id, owner_id=owner_id)
    if task is None:
        return None
    require_version(task, expected_usn)
    changes = data.model_dump(exclude_unset=True)
    if data.category_id is not None or "dependency_ids" in changes:
        category = get_board_category_by_id(db, data.category_id or task.category_id, owner_id=owner_id)
        if category is None:
            return None
        if category.id != task.category_id:
            old = get_board_category_by_id(db, task.category_id, owner_id=owner_id)
            if old.board_id != category.board_id:
                if task.dependency_ids or db.scalar(dependents(owner_id, task_id).limit(1)) is not None:
                    raise DependencyError("Перед переносом на другую доску удалите связи задачи.")
        if "dependency_ids" in changes:
            changes["dependency_ids"] = validate_dependencies(
                db, owner_id, category.board_id, data.dependency_ids, task_id
            )

    if changes.get("status", task.status):
        # A completion request must respect both existing and newly added dependencies.
        require_completed(db, owner_id, task.dependency_ids + changes.get("dependency_ids", []))
    elif task.status:
        title = db.scalar(dependents(owner_id, task_id).where(Task.status.is_(True)).limit(1))
        if title is not None:
            raise DependencyError(f"Сначала снимите отметку о выполнении с задачи «{title}».")
    return update_record(db, task, changes)


def delete_task(
    db: Session, task_id: int, *, owner_id: int, expected_usn: int | None = None
) -> Task | None:
    lock_owner(db, owner_id)
    task = get_task_by_id(db, task_id, owner_id=owner_id)
    if task is None:
        return None
    require_version(task, expected_usn)
    soft_delete_records(db, owner_id, [task])
    return task
