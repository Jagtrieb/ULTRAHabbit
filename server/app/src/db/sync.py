from collections import defaultdict
from collections.abc import Sequence
from datetime import datetime, timezone
from typing import TypeVar
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, aliased

from src.db.errors import SyncConflictError
from src.models import Board, BoardCategory, Tag, Task, TaskDependency, TaskTag, User
from src.models.sync import SyncedRecord
from src.schemas.board import BoardRead
from src.schemas.board_category import BoardCategoryRead
from src.schemas.sync_changes import SyncChanges, SyncedTask
from src.schemas.tag import TagRead
from src.schemas.task import TaskRead


Record = TypeVar("Record", bound=SyncedRecord)


def lock_owner(db: Session, owner_id: int) -> bool:
    # Serialize writes across all of this owner's synchronized tables.
    statement = select(User.id).where(User.id == owner_id).with_for_update(key_share=True)
    return db.scalar(statement) is not None


def current_usn(db: Session, owner_id: int) -> int:
    # Keep tombstones in this calculation so a deletion never rewinds the cursor.
    latest = [
        select(func.max(model.usn)).where(model.user_id == owner_id).scalar_subquery()
        for model in (Board, BoardCategory, Task, Tag)
    ]
    return db.execute(select(func.coalesce(func.greatest(*latest), 0))).scalar_one()


def next_usn(db: Session, owner_id: int) -> int:
    return current_usn(db, owner_id) + 1


def require_version(record: SyncedRecord, expected_usn: int | None) -> None:
    if expected_usn is not None and record.usn != expected_usn:
        raise SyncConflictError(f"Expected USN {expected_usn}, found {record.usn}")


def validate_cursor(cursor: int, latest_usn: int) -> None:
    if not 0 <= cursor <= latest_usn:
        raise SyncConflictError("USN cursor is outside this account's sync history")


def get_record(
    db: Session, model: type[Record], record_id: int, owner_id: int
) -> Record | None:
    return db.scalar(
        select(model)
        .where(model.id == record_id, model.user_id == owner_id, model.deleted_at.is_(None))
        .execution_options(populate_existing=True)
    )


def list_records(
    db: Session, model: type[Record], owner_id: int, *, since_usn: int | None = None
) -> list[Record]:
    statement = select(model).where(model.user_id == owner_id)
    if since_usn is None:
        statement = statement.where(model.deleted_at.is_(None)).order_by(model.id)
    else:
        statement = statement.where(model.usn > since_usn).order_by(model.usn, model.id)
    return list(db.scalars(statement.execution_options(populate_existing=True)))


def get_sync_changes(db: Session, owner_id: int, *, since_usn: int = 0) -> SyncChanges | None:
    """Read one account's delta and cursor. End the transaction to release the owner lock."""
    if not lock_owner(db, owner_id):
        return None
    cursor = current_usn(db, owner_id)
    validate_cursor(since_usn, cursor)

    boards = list_records(db, Board, owner_id, since_usn=since_usn)
    categories = list_records(db, BoardCategory, owner_id, since_usn=since_usn)
    tasks = list_records(db, Task, owner_id, since_usn=since_usn)
    tags = list_records(db, Tag, owner_id, since_usn=since_usn)

    tag_ids_by_task: dict[int, list[int]] = defaultdict(list)
    dependency_ids_by_task: dict[int, list[int]] = defaultdict(list)
    if tasks:
        links = db.execute(
            select(TaskTag.task_id, TaskTag.tag_id)
            .join(Task, Task.id == TaskTag.task_id)
            .join(Tag, Tag.id == TaskTag.tag_id)
            .where(
                Task.user_id == owner_id, Task.usn > since_usn, Task.deleted_at.is_(None),
                Tag.user_id == owner_id, Tag.deleted_at.is_(None),
            )
            .order_by(TaskTag.tag_id)
        )
        for task_id, tag_id in links:
            tag_ids_by_task[task_id].append(tag_id)

        prerequisite = aliased(Task)
        dependencies = db.execute(
            select(TaskDependency.task_id, TaskDependency.depends_on_id)
            .join(Task, Task.id == TaskDependency.task_id)
            .join(prerequisite, prerequisite.id == TaskDependency.depends_on_id)
            .where(
                Task.user_id == owner_id, Task.usn > since_usn, Task.deleted_at.is_(None),
                prerequisite.user_id == owner_id, prerequisite.deleted_at.is_(None),
            )
            .order_by(TaskDependency.depends_on_id)
        )
        for task_id, depends_on_id in dependencies:
            dependency_ids_by_task[task_id].append(depends_on_id)

    return SyncChanges(
        next_usn=cursor,
        boards=[BoardRead.model_validate(board) for board in boards],
        board_categories=[BoardCategoryRead.model_validate(category) for category in categories],
        tasks=[
            SyncedTask(
                **TaskRead.model_validate(task).model_dump(),
                tag_ids=tag_ids_by_task[task.id],
                dependency_ids=dependency_ids_by_task[task.id],
            )
            for task in tasks
        ],
        tags=[TagRead.model_validate(tag) for tag in tags],
    )


def create_record(
    db: Session, model: type[Record], owner_id: int, client_id: UUID, values: dict
) -> Record:
    existing = db.scalar(
        select(model).where(model.user_id == owner_id, model.client_id == client_id)
        .execution_options(populate_existing=True)
    )
    if existing is not None:
        if existing.deleted_at is None and all(
            getattr(existing, key) == value for key, value in values.items()
        ):
            return existing
        raise SyncConflictError(f"{model.__name__} client_id is already in use")

    record = model(user_id=owner_id, client_id=client_id, usn=next_usn(db, owner_id), **values)
    db.add(record)
    db.flush()
    return record


def update_record(db: Session, record: Record, changes: dict) -> Record:
    changes = {name: value for name, value in changes.items() if getattr(record, name) != value}
    if changes:
        record.usn = next_usn(db, record.user_id)
        for name, value in changes.items():
            setattr(record, name, value)
        db.flush()
    return record


def version_records(db: Session, owner_id: int, records: Sequence[SyncedRecord]) -> None:
    first_usn = next_usn(db, owner_id)
    for usn, record in enumerate(records, start=first_usn):
        record.usn = usn
    db.flush()


def soft_delete_records(
    db: Session,
    owner_id: int,
    records: Sequence[SyncedRecord],
    *,
    affected: Sequence[SyncedRecord] = (),
    base_usn: int | None = None,
) -> None:
    if base_usn is not None:
        validate_cursor(base_usn, current_usn(db, owner_id))
        if any(record.usn > base_usn for record in records):
            raise SyncConflictError("A record in the deletion has changed since the client's last sync")
    deleted_task_ids = {record.id for record in records if isinstance(record, Task)}
    dependent_tasks = []
    if deleted_task_ids:
        dependent_tasks = list(db.scalars(
            select(Task)
            .join(TaskDependency, TaskDependency.task_id == Task.id)
            .where(
                TaskDependency.depends_on_id.in_(deleted_task_ids),
                Task.id.not_in(deleted_task_ids),
                Task.user_id == owner_id,
                Task.deleted_at.is_(None),
            )
            .distinct()
            .order_by(Task.id)
        ))
    deleted_at = datetime.now(timezone.utc)
    for record in records:
        record.deleted_at = deleted_at
    version_records(db, owner_id, list(dict.fromkeys([*records, *affected, *dependent_tasks])))
