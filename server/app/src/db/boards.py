from sqlalchemy import select
from sqlalchemy.orm import Session

from src.db.errors import SyncConflictError
from src.db.sync import (
    create_record, get_record, list_records, lock_owner, require_version,
    soft_delete_records, update_record,
)
from src.models import Board, BoardCategory, Task
from src.schemas.board import BoardCreate, BoardUpdate


def create_board(db: Session, owner_id: int, data: BoardCreate) -> tuple[Board, bool] | None:
    if not lock_owner(db, owner_id):
        return None
    return create_record(db, Board, owner_id, data.client_id, data.model_dump(exclude={"client_id"}))


def get_board_by_id(db: Session, board_id: int, *, owner_id: int) -> Board | None:
    return get_record(db, Board, board_id, owner_id)


def list_boards_by_user_id(
    db: Session, owner_id: int, *, since_usn: int | None = None
) -> list[Board]:
    return list_records(db, Board, owner_id, since_usn=since_usn)


def list_categories_by_board_id(
    db: Session, board_id: int, *, owner_id: int
) -> list[BoardCategory]:
    return list(db.scalars(
        select(BoardCategory).where(
            BoardCategory.board_id == board_id,
            BoardCategory.user_id == owner_id,
            BoardCategory.deleted_at.is_(None),
        )
        .order_by(BoardCategory.id)
        .execution_options(populate_existing=True)
    ))


def list_tasks_by_board_id(
    db: Session, board_id: int, *, owner_id: int
) -> list[Task]:
    return list(db.scalars(
        select(Task).join(BoardCategory, Task.category_id == BoardCategory.id)
        .where(
            BoardCategory.board_id == board_id,
            BoardCategory.user_id == owner_id,
            BoardCategory.deleted_at.is_(None),
            Task.user_id == owner_id,
            Task.deleted_at.is_(None),
        )
        .order_by(Task.id)
        .execution_options(populate_existing=True)
    ))


def update_board(
    db: Session, board_id: int, data: BoardUpdate, *, owner_id: int, expected_usn: int | None = None
) -> Board | None:
    lock_owner(db, owner_id)
    board = get_board_by_id(db, board_id, owner_id=owner_id)
    if board is None:
        return None
    require_version(board, expected_usn)
    return update_record(db, board, data.model_dump(exclude_unset=True))


def delete_board(
    db: Session, board_id: int, *, owner_id: int,
    expected_usn: int | None = None, base_usn: int | None = None,
) -> Board | None:
    lock_owner(db, owner_id)
    board = get_board_by_id(db, board_id, owner_id=owner_id)
    if board is None:
        return None
    if base_usn is None:
        raise SyncConflictError("Cascade deletion requires the client sync cursor (base_usn)")
    require_version(board, expected_usn)
    categories = list_categories_by_board_id(db, board.id, owner_id=owner_id)
    tasks = list(db.scalars(
        select(Task).join(BoardCategory, Task.category_id == BoardCategory.id)
        .where(BoardCategory.board_id == board.id, Task.user_id == owner_id, Task.deleted_at.is_(None))
        .order_by(Task.id)
        .execution_options(populate_existing=True)
    ))
    soft_delete_records(db, owner_id, [*tasks, *categories, board], base_usn=base_usn)
    return board
