from sqlalchemy.orm import Session

from src.db.board_categories import get_board_category_by_id
from src.db.sync import (
    create_record, get_record, list_records, lock_owner, require_version,
    soft_delete_records, update_record,
)
from src.models import Task
from src.schemas.task import TaskCreate, TaskUpdate


def create_task(db: Session, owner_id: int, data: TaskCreate) -> tuple[Task, bool] | None:
    lock_owner(db, owner_id)
    if get_board_category_by_id(db, data.category_id, owner_id=owner_id) is None:
        return None
    return create_record(db, Task, owner_id, data.client_id, data.model_dump(exclude={"client_id"}))


def get_task_by_id(db: Session, task_id: int, *, owner_id: int) -> Task | None:
    return get_record(db, Task, task_id, owner_id)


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
    if data.category_id is not None and get_board_category_by_id(
        db, data.category_id, owner_id=owner_id
    ) is None:
        return None
    return update_record(db, task, data.model_dump(exclude_unset=True))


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
