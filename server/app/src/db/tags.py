from sqlalchemy import select
from sqlalchemy.orm import Session

from src.db.sync import (
    create_record, get_record, list_records, lock_owner, require_version,
    soft_delete_records, update_record,
)
from src.models import Tag, Task, TaskTag
from src.schemas.tag import TagCreate, TagUpdate


def create_tag(db: Session, owner_id: int, data: TagCreate) -> tuple[Tag, bool] | None:
    if not lock_owner(db, owner_id):
        return None
    return create_record(db, Tag, owner_id, data.client_id, data.model_dump(exclude={"client_id"}))


def get_tag_by_id(db: Session, tag_id: int, *, owner_id: int) -> Tag | None:
    return get_record(db, Tag, tag_id, owner_id)


def list_tags_by_user_id(
    db: Session, owner_id: int, *, since_usn: int | None = None
) -> list[Tag]:
    return list_records(db, Tag, owner_id, since_usn=since_usn)


def update_tag(
    db: Session, tag_id: int, data: TagUpdate, *, owner_id: int, expected_usn: int | None = None
) -> Tag | None:
    lock_owner(db, owner_id)
    tag = get_tag_by_id(db, tag_id, owner_id=owner_id)
    if tag is None:
        return None
    require_version(tag, expected_usn)
    return update_record(db, tag, data.model_dump(exclude_unset=True))


def delete_tag(
    db: Session, tag_id: int, *, owner_id: int, expected_usn: int | None = None
) -> Tag | None:
    lock_owner(db, owner_id)
    tag = get_tag_by_id(db, tag_id, owner_id=owner_id)
    if tag is None:
        return None
    require_version(tag, expected_usn)
    linked_tasks = list(db.scalars(
        select(Task).join(TaskTag, TaskTag.task_id == Task.id)
        .where(TaskTag.tag_id == tag.id, Task.user_id == owner_id, Task.deleted_at.is_(None))
        .order_by(Task.id)
        .execution_options(populate_existing=True)
    ))
    soft_delete_records(db, owner_id, [tag], affected=linked_tasks)
    return tag
