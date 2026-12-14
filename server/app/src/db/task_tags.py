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


def replace_task_tags(
    db: Session, task_id: int, tag_ids: list[int], *, owner_id: int, expected_usn: int
) -> bool:
    """Replace active links and version the task once if its tag set changes."""
    if not lock_owner(db, owner_id):
        return False
    task = get_task_by_id(db, task_id, owner_id=owner_id)
    if task is None:
        return False
    require_version(task, expected_usn)

    requested = set(tag_ids)
    if requested:
        available = set(db.scalars(
            select(Tag.id).where(
                Tag.id.in_(requested), Tag.user_id == owner_id, Tag.deleted_at.is_(None)
            )
        ))
        if available != requested:
            return False

    links = db.scalars(
        select(TaskTag).join(Tag, Tag.id == TaskTag.tag_id)
        .where(TaskTag.task_id == task_id, Tag.user_id == owner_id, Tag.deleted_at.is_(None))
    )
    current = {link.tag_id: link for link in links}
    if requested == current.keys():
        return True

    for tag_id in current.keys() - requested:
        db.delete(current[tag_id])
    for tag_id in requested - current.keys():
        db.add(TaskTag(task_id=task_id, tag_id=tag_id))
    version_records(db, owner_id, [task])
    return True
