from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, Response, UploadFile
from sqlalchemy.exc import IntegrityError

from src.algorithms.bst import top_by_bst
from src.algorithms.filtering import filter_tasks
from src.algorithms.searching import BinarySearch_tasks, LS_tasks
from src.algorithms.sorting import insertion_sort, merge_sort, quick_hoare_sort
from src.algorithms.statistics import get_board_statistics, top_by_sort
from src.routers.dependencies import DB, CurrentUser

from src.db.boards import (get_board_by_id, 
                           list_boards_by_user_id, 
                           create_board, 
                           update_board, 
                           delete_board,
                           list_categories_by_board_id,
                           list_tasks_by_board_id)
from src.db.tags import list_tags_by_user_id
from src.db.task_import import import_tasks
from src.db.errors import SyncConflictError
from src.db.sync import lock_owner, build_synced_tasks, current_usn

from src.schemas.board import BoardRead, BoardCreate, BoardUpdate
from src.schemas.board_content import ContentRead
from src.schemas.task_filter import TaskFilter
from src.schemas.statistics import StatisticsRead
from src.schemas.task import TaskRead
from src.schemas.task_import import parse_tasks
from src.schemas.sync import DatabaseId

router = APIRouter(prefix="/board", tags=["boards"])


@router.post("/{board_id}/import", status_code=201)
def import_board_tasks(
    db: DB, user: CurrentUser, board_id: DatabaseId, category_id: DatabaseId, file: UploadFile
) -> dict[str, int]:
    extension = Path(file.filename or "").suffix.lower()
    if extension not in {".json", ".csv"}:
        raise HTTPException(415, {"import": "Выберите файл JSON или CSV."})
    data = file.file.read(1_000_001)
    if len(data) > 1_000_000:
        raise HTTPException(413, {"import": "Размер файла превышает 1 МБ."})
    try:
        rows = parse_tasks(data, extension, user.timezone)
    except ValueError as exc:
        raise HTTPException(422, {"import": str(exc)}) from exc

    try:
        count = import_tasks(db, user.id, board_id, category_id, rows)
        if count is None:
            db.rollback()
            raise HTTPException(404, {"import": "На этой доске нет выбранного этапа."})
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, {"import": "Не удалось сохранить задачи. Проверьте данные."}) from exc
    return {"imported": count}


@router.get("", status_code=200, response_model=list[BoardRead])
def list_user_boards(db: DB, user: CurrentUser):
    boards = list_boards_by_user_id(db, owner_id=user.id)
    return boards

@router.get("/{board_id}/content", status_code=200, response_model=ContentRead)
def get_board_content(db: DB, user: CurrentUser, board_id: int, criteria: Annotated[TaskFilter, Query()]):
    if criteria.deadline_from and criteria.deadline_to and criteria.deadline_from > criteria.deadline_to:
        raise HTTPException(422, "Invalid deadline range")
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
    # A filter can hide an unfinished prerequisite.
    unfinished = {task.id for task in result.tasks if not task.status}
    result.tasks = filter_tasks(result.tasks, criteria, user.timezone)
    if criteria.search:
        search = BinarySearch_tasks if criteria.search_algorithm == "binary" else LS_tasks
        result.tasks = search(result.tasks, criteria.search)
    result.blocked_task_ids = [
        task.id for task in result.tasks if not unfinished.isdisjoint(task.dependency_ids)
    ]
    if criteria.sort_by:
        sort = {"merge": merge_sort, "quick": quick_hoare_sort, "insertion": insertion_sort}
        keys = {
            "title": lambda task: task.title.casefold(),
            "priority": lambda task: task.priority,
            "deadline": lambda task: task.deadline,
        }
        result.tasks = sort[criteria.sort_algorithm](result.tasks, keys[criteria.sort_by], criteria.order == "desc")
    return result

def _board_tasks(db: DB, user: CurrentUser, board_id: int):
    board = get_board_by_id(db, board_id, owner_id=user.id)
    if board is None:
        raise HTTPException(404, "No such board for this user")
    return list_tasks_by_board_id(db, board_id, owner_id=user.id)


@router.get("/{board_id}/statistics", response_model=StatisticsRead)
def get_stats(db: DB, user: CurrentUser, board_id: int):
    return get_board_statistics(_board_tasks(db, user, board_id))


@router.get("/{board_id}/top", response_model=list[TaskRead])
def get_top_tasks(
    db: DB, user: CurrentUser, board_id: int,
    n: Annotated[int, Query(ge=1)] = 5, algorithm: Literal["sort", "bst"] = "sort",
):
    tasks = _board_tasks(db, user, board_id)
    if algorithm == "bst":
        return top_by_bst(tasks, n)
    return top_by_sort(tasks, n)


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
