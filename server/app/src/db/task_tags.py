from sqlalchemy import select
from sqlalchemy.orm import Session

from src.db.sync import lock_owner, require_version, version_records
from src.db.tags import get_tag_by_id
from src.db.tasks import get_task_by_id
from src.models import Tag, Task, TaskTag


def add_task_tag(
    db: Session, task_id: int, tag_id: int, *, owner_id: int, expected_usn: int | None = None
) -> TaskTag | None:
    lock_owner(db, owner_id)
    task = get_task_by_id(db, task_id, owner_id=owner_id)
    if task is None or get_tag_by_id(db, tag_id, owner_id=owner_id) is None:
        return None
    link = db.get(TaskTag, (task_id, tag_id), populate_existing=True)
    if link is None:
        require_version(task, expected_usn)
        link = TaskTag(task_id=task_id, tag_id=tag_id)
        db.add(link)
        version_records(db, owner_id, [task])
    return link


def list_tags_by_task_id(db: Session, task_id: int, *, owner_id: int) -> list[Tag]:
    return list(db.scalars(
        select(Tag).join(TaskTag, TaskTag.tag_id == Tag.id).join(Task, Task.id == TaskTag.task_id)
        .where(
            Task.id == task_id, Task.user_id == owner_id, Task.deleted_at.is_(None),
            Tag.user_id == owner_id, Tag.deleted_at.is_(None),
        )
        .order_by(Tag.id)
        .execution_options(populate_existing=True)
    ))


def delete_task_tag(
    db: Session, task_id: int, tag_id: int, *, owner_id: int, expected_usn: int | None = None
) -> bool:
    lock_owner(db, owner_id)
    task = get_task_by_id(db, task_id, owner_id=owner_id)
    if task is None or get_tag_by_id(db, tag_id, owner_id=owner_id) is None:
        return False
    link = db.get(TaskTag, (task_id, tag_id), populate_existing=True)
    if link is None:
        return False
    require_version(task, expected_usn)
    db.delete(link)
    version_records(db, owner_id, [task])
    return True
