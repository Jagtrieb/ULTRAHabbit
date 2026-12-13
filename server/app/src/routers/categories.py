from src.routers.dependencies import DB, CurrentUser
from src.schemas.board_category import BoardCategoryRead, BoardCategoryCreate, BoardCategoryUpdate

from src.db.board_categories import (
    create_board_category, 
    update_board_category, 
    get_board_category_by_id,
    list_board_categories_by_user_id, 
    delete_board_category,
)
from src.db.errors import SyncConflictError

from fastapi import APIRouter, HTTPException, Response
from sqlalchemy.exc import IntegrityError

router = APIRouter(prefix="/category", tags=["categories"])

@router.get("", status_code=200, response_model=list[BoardCategoryRead])
def list_user_categories(db: DB, user: CurrentUser):
    categories = list_board_categories_by_user_id(db, owner_id=user.id)
    return categories

@router.get("/{category_id}", status_code=200, response_model=BoardCategoryRead)
def get_board_category(db: DB, user: CurrentUser, category_id: int):
    category = get_board_category_by_id(db, category_id=category_id, owner_id=user.id)
    if category is None:
        raise HTTPException(404, "No such board category for this user")
    return category

@router.post("", status_code=201, response_model=BoardCategoryRead)
def create_new_category(db: DB, user: CurrentUser, body: BoardCategoryCreate, response: Response):
    try:
        result = create_board_category(db, user.id, data=body)
        if result is None:
            raise HTTPException(404, "No such board")
        board_category, created = result
        db.commit()
    except SyncConflictError as e:
        db.rollback()
        raise HTTPException(409, str(e))
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Board Category name is already in use")
    if not created:
            response.status_code = 200
    return board_category

@router.patch("/{category_id}", status_code=200, response_model=BoardCategoryRead)
def update_current_category(
        db: DB, user: CurrentUser, body: BoardCategoryUpdate, category_id: int, expected_usn: int
    ):
    try:
        category = update_board_category(db, category_id, body, owner_id=user.id, expected_usn=expected_usn)
        if category is None:
            db.rollback()
            raise HTTPException(404, "No such board category")
        db.commit()
    except SyncConflictError as e:
        db.rollback()
        raise HTTPException(409, str(e))
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Board Category name is already in use")
    return category

@router.delete("/{category_id}", status_code=204)
def delete_current_category(db: DB, user: CurrentUser, category_id: int, expected_usn: int, base_usn: int):
    try:
        category = delete_board_category(db, category_id, owner_id=user.id, expected_usn=expected_usn, base_usn=base_usn)
        if category is None:
            db.rollback()
            raise HTTPException(404, "No such board category")
    except SyncConflictError as e:
        db.rollback()
        raise HTTPException(409, str(e))
    db.commit()