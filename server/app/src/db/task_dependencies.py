from sqlalchemy import select
from sqlalchemy.orm import Session, aliased

from src.db.errors import SyncConflictError
from src.db.sync import lock_owner, require_version, version_records
from src.db.tasks import get_task_by_id
from src.models import Task, TaskDependency


def _would_create_cycle(db: Session, task_id: int, depends_on_id: int, owner_id: int) -> bool:
    reachable = select(Task.id).where(Task.id == depends_on_id).cte(recursive=True)
    reachable = reachable.union(
        select(TaskDependency.depends_on_id)
        .join(reachable, reachable.c.id == TaskDependency.task_id)
        .join(Task, Task.id == TaskDependency.depends_on_id)
        .where(Task.user_id == owner_id, Task.deleted_at.is_(None))
    )
    return db.scalar(select(reachable.c.id).where(reachable.c.id == task_id)) is not None


def add_task_dependency(
    db: Session, task_id: int, depends_on_id: int, *,
    owner_id: int, expected_usn: int | None = None,
) -> TaskDependency | None:
    lock_owner(db, owner_id)
    task = get_task_by_id(db, task_id, owner_id=owner_id)
    if task is None or get_task_by_id(db, depends_on_id, owner_id=owner_id) is None:
        return None

    link = db.get(TaskDependency, (task_id, depends_on_id), populate_existing=True)
    if link is not None:
        return link

    require_version(task, expected_usn)
    if _would_create_cycle(db, task_id, depends_on_id, owner_id):
        raise SyncConflictError("This dependency would create a cycle")
    link = TaskDependency(task_id=task_id, depends_on_id=depends_on_id)
    db.add(link)
    version_records(db, owner_id, [task])
    return link


def list_task_dependencies(db: Session, task_id: int, *, owner_id: int) -> list[int]:
    prerequisite = aliased(Task)
    statement = (
        select(TaskDependency.depends_on_id)
        .join(Task, Task.id == TaskDependency.task_id)
        .join(prerequisite, prerequisite.id == TaskDependency.depends_on_id)
        .where(
            Task.id == task_id, Task.user_id == owner_id, Task.deleted_at.is_(None),
            prerequisite.user_id == owner_id, prerequisite.deleted_at.is_(None),
        )
        .order_by(TaskDependency.depends_on_id)
    )
    return list(db.scalars(statement))


def delete_task_dependency(
    db: Session, task_id: int, depends_on_id: int, *,
    owner_id: int, expected_usn: int | None = None,
) -> bool:
    lock_owner(db, owner_id)
    task = get_task_by_id(db, task_id, owner_id=owner_id)
    if task is None or get_task_by_id(db, depends_on_id, owner_id=owner_id) is None:
        return False

    link = db.get(TaskDependency, (task_id, depends_on_id), populate_existing=True)
    if link is None:
        return False

    require_version(task, expected_usn)
    db.delete(link)
    version_records(db, owner_id, [task])
    return True
