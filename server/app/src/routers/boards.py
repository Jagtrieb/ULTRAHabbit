from src.routers.dependencies import DB, CurrentUser

from src.db.boards import (get_board_by_id, 
                           list_boards_by_user_id, 
                           create_board, 
                           update_board, 
                           delete_board,
                           list_categories_by_board_id,
                           list_tasks_by_board_id)
from src.db.tags import list_tags_by_user_id
from src.db.errors import SyncConflictError
from src.db.sync import lock_owner, build_synced_tasks, current_usn

from fastapi import APIRouter, HTTPException, Response

from src.schemas.board import BoardRead, BoardCreate, BoardUpdate
from src.schemas.board_content import ContentRead

router = APIRouter(prefix="/board", tags=["boards"])

@router.get("", status_code=200, response_model=list[BoardRead])
def list_user_boards(db: DB, user: CurrentUser):
    boards = list_boards_by_user_id(db, owner_id=user.id)
    return boards

@router.get("/{board_id}/content", status_code=200, response_model=ContentRead)
def get_board_content(db: DB, user: CurrentUser, board_id: int):
    lock_owner(db, owner_id=user.id)
    board = get_board_by_id(db, board_id, owner_id=user.id)
    if board is None:
        raise HTTPException(404, "No such board")
    categories = list_categories_by_board_id(db, board_id, owner_id=user.id)
    tasks = list_tasks_by_board_id(db, board_id, owner_id=user.id)
    tags = list_tags_by_user_id(db, user.id)
    result = ContentRead(
        board=board,
        categories=categories,
        tasks=build_synced_tasks(db, tasks, owner_id=user.id),
        tags=tags,
        base_usn=current_usn(db, user.id)
    )
    db.commit()
    return result

@router.get("/{board_id}", status_code=200, response_model=BoardRead)
def get_board(db: DB, user: CurrentUser, board_id: int):
    board = get_board_by_id(db, board_id=board_id, owner_id=user.id)
    if board is None:
        raise HTTPException(404, "No such board for this user")
    return board

@router.post("", status_code=201, response_model=BoardRead)
def create_new_board(db: DB, user: CurrentUser, body: BoardCreate, response: Response):
    try:
        result = create_board(db, user.id, data=body)
        if result is None:
            raise HTTPException(404, "No such user")
        board, created = result
        db.commit()
    except SyncConflictError as e:
        db.rollback()
        raise HTTPException(409, str(e))
    if not created:
            response.status_code = 200
    return board

@router.patch("/{board_id}", status_code=200, response_model=BoardRead)
def update_current_board(db: DB, user: CurrentUser, body: BoardUpdate, board_id: int, expected_usn: int):
    try:
        board = update_board(db, board_id, body, owner_id=user.id, expected_usn=expected_usn)
        if board is None:
            db.rollback()
            raise HTTPException(404, "No such board")
        db.commit()
    except SyncConflictError as e:
        db.rollback()
        raise HTTPException(409, str(e))
    return board

@router.delete("/{board_id}", status_code=204)
def delete_current_board(db: DB, user: CurrentUser, board_id: int, expected_usn: int, base_usn: int):
    try:
        board = delete_board(db, board_id, owner_id=user.id, expected_usn=expected_usn, base_usn=base_usn)
        if board is None:
            db.rollback()
            raise HTTPException(404, "No such board")
    except SyncConflictError as e:
        db.rollback()
        raise HTTPException(409, str(e))
    db.commit()