from src.routers.dependencies import DB, CurrentUser

from src.db.task_tags import replace_task_tags
from src.db.tasks import (
    create_subtask, create_task, delete_task, get_task_by_id, list_tasks_by_user_id, update_task,
)
from src.db.errors import DependencyError, SyncConflictError

from fastapi import APIRouter, HTTPException, Response

from src.schemas.tag import TaskTagsUpdate
from src.schemas.task import SubtaskCreate, SubtaskRead, TaskRead, TaskCreate, TaskUpdate

router = APIRouter(prefix="/task", tags=["tasks"])

@router.get("", status_code=200, response_model=list[TaskRead])
def list_user_tasks(db: DB, user: CurrentUser):
    tasks = list_tasks_by_user_id(db, owner_id=user.id)
    return tasks

@router.get("/{task_id}", status_code=200, response_model=TaskRead)
def get_task(db: DB, user: CurrentUser, task_id: int):
    task = get_task_by_id(db, task_id=task_id, owner_id=user.id)
    if task is None:
        raise HTTPException(404, "No such task for this user")
    return task

@router.post("/{task_id}/subtasks", status_code=201, response_model=SubtaskRead)
def add_subtask(
    db: DB, user: CurrentUser, task_id: int, body: SubtaskCreate, expected_usn: int, response: Response
):
    try:
        result = create_subtask(db, task_id, body, owner_id=user.id, expected_usn=expected_usn)
        if result is None:
            raise HTTPException(404, "No such task")
        parent, child, created = result
        db.commit()
    except (DependencyError, SyncConflictError) as e:
        db.rollback()
        message = str(e) if isinstance(e, DependencyError) else "Задача изменилась. Откройте её заново."
        raise HTTPException(409, {"dependency": message}) from e
    if not created:
        response.status_code = 200
    return SubtaskRead(parent=parent, child=child)


@router.put("/{task_id}/tags", status_code=204)
def update_task_tags(
    db: DB, user: CurrentUser, task_id: int, body: TaskTagsUpdate, expected_usn: int
):
    try:
        updated = replace_task_tags(
            db, task_id, body.tag_ids, owner_id=user.id, expected_usn=expected_usn
        )
        if not updated:
            db.rollback()
            raise HTTPException(404, "No such task or tag")
        db.commit()
    except SyncConflictError as e:
        db.rollback()
        raise HTTPException(409, str(e)) from e

@router.post("", status_code=201, response_model=TaskRead)
def create_new_task(db: DB, user: CurrentUser, body: TaskCreate, response: Response):
    try:
        result = create_task(db, user.id, data=body)
        if result is None:
            raise HTTPException(404, "No such category")
        task, created = result
        db.commit()
    except DependencyError as e:
        db.rollback()
        raise HTTPException(409, {"dependency": str(e)}) from e
    except SyncConflictError as e:
        db.rollback()
        raise HTTPException(409, str(e))
    if not created:
        response.status_code = 200
    return task

@router.patch("/{task_id}", status_code=200, response_model=TaskRead)
def update_current_task(db: DB, user: CurrentUser, body: TaskUpdate, task_id: int, expected_usn: int):
    try:
        task = update_task(db, task_id, body, owner_id=user.id, expected_usn=expected_usn)
        if task is None:
            db.rollback()
            raise HTTPException(404, "No such task")
        db.commit()
    except DependencyError as e:
        db.rollback()
        raise HTTPException(409, {"dependency": str(e)}) from e
    except SyncConflictError as e:
        db.rollback()
        raise HTTPException(409, str(e))
    return task

@router.delete("/{task_id}", status_code=204)
def delete_current_task(db: DB, user: CurrentUser, task_id: int, expected_usn: int):
    try:
        task = delete_task(db, task_id, owner_id=user.id, expected_usn=expected_usn)
        if task is None:
            db.rollback()
            raise HTTPException(404, "No such task")
    except SyncConflictError as e:
        db.rollback()
        raise HTTPException(409, str(e))
    db.commit()
