from sqlalchemy import select
from sqlalchemy.orm import Session

from src.db.boards import get_board_by_id
from src.db.errors import SyncConflictError
from src.db.sync import (
    create_record, get_record, list_records, lock_owner, require_version,
    soft_delete_records, update_record,
)
from src.models import BoardCategory, Task
from src.schemas.board_category import BoardCategoryCreate, BoardCategoryUpdate


def create_board_category(
    db: Session, owner_id: int, data: BoardCategoryCreate
) -> tuple[BoardCategory, bool] | None:
    lock_owner(db, owner_id)
    if get_board_by_id(db, data.board_id, owner_id=owner_id) is None:
        return None
    return create_record(
        db, BoardCategory, owner_id, data.client_id, data.model_dump(exclude={"client_id"})
    )


def get_board_category_by_id(
    db: Session, category_id: int, *, owner_id: int
) -> BoardCategory | None:
    return get_record(db, BoardCategory, category_id, owner_id)


def list_board_categories_by_user_id(
    db: Session, owner_id: int, *, since_usn: int | None = None
) -> list[BoardCategory]:
    return list_records(db, BoardCategory, owner_id, since_usn=since_usn)


def update_board_category(
    db: Session, category_id: int, data: BoardCategoryUpdate, *, owner_id: int, expected_usn: int | None = None
) -> BoardCategory | None:
    lock_owner(db, owner_id)
    category = get_board_category_by_id(db, category_id, owner_id=owner_id)
    if category is None:
        return None
    require_version(category, expected_usn)
    return update_record(db, category, data.model_dump(exclude_unset=True))


def delete_board_category(
    db: Session, category_id: int, *, owner_id: int,
    expected_usn: int | None = None, base_usn: int | None = None,
) -> BoardCategory | None:
    lock_owner(db, owner_id)
    category = get_board_category_by_id(db, category_id, owner_id=owner_id)
    if category is None:
        return None
    if base_usn is None:
        raise SyncConflictError("Cascade deletion requires the client sync cursor (base_usn)")
    require_version(category, expected_usn)
    tasks = list(db.scalars(
        select(Task).where(Task.category_id == category.id, Task.user_id == owner_id, Task.deleted_at.is_(None))
        .order_by(Task.id)
        .execution_options(populate_existing=True)
    ))
    soft_delete_records(db, owner_id, [*tasks, category], base_usn=base_usn)
    return category
