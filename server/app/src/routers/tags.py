from src.routers.dependencies import DB, CurrentUser

from src.db.tags import get_tag_by_id, list_tags_by_user_id, create_tag,  update_tag, delete_tag
from src.db.errors import SyncConflictError

from fastapi import APIRouter, HTTPException, Response
from sqlalchemy.exc import IntegrityError

from src.schemas.tag import TagCreate, TagRead, TagUpdate

router = APIRouter(prefix="/tag", tags=["tags"])

@router.get("", status_code=200, response_model=list[TagRead])
def list_user_tags(db: DB, user: CurrentUser):
    tags = list_tags_by_user_id(db, user.id)
    return tags

@router.get("/{tag_id}", status_code=200, response_model=TagRead)
def get_tag(db: DB, user: CurrentUser, tag_id: int):
    tag = get_tag_by_id(db, tag_id, owner_id=user.id)
    if tag is None:
        raise HTTPException(404, "No such tag")
    return tag

@router.post("", status_code=201, response_model=TagRead)
def create_new_tag(db: DB, user: CurrentUser, body:TagCreate, response: Response):
    try:
        result = create_tag(db, user.id, body)
        if result is None:
            db.rollback()
            raise HTTPException(404, "No such user")
        db.commit()
    except SyncConflictError as e:
        db.rollback()
        raise HTTPException(409, str(e))
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Tag name is already in use")

    tag, created = result
    if not created:
        response.status_code = 200
    return tag

@router.patch("/{tag_id}", status_code=200, response_model=TagRead)
def update_current_tag(db: DB, user: CurrentUser, tag_id: int, body:TagUpdate, expected_usn: int):
    try:
        tag = update_tag(db, tag_id, body, owner_id=user.id, expected_usn=expected_usn)
        if tag is None:
            db.rollback()
            raise HTTPException(404, "No such tag")
        db.commit()
    except SyncConflictError as e:
        db.rollback()
        raise HTTPException(409, str(e))
    except IntegrityError:
            db.rollback()
            raise HTTPException(409, "Tag name is already in use")
    return tag
    
@router.delete("/{tag_id}", status_code=204)
def delete_current_tag(db: DB, user: CurrentUser, tag_id: int, expected_usn: int):
    try:
        tag = delete_tag(db, tag_id, owner_id=user.id, expected_usn=expected_usn)
        if tag is None:
            raise HTTPException(404, "No such tag")
    except SyncConflictError as e:
        db.rollback()
        raise HTTPException(409, str(e))
    db.commit()
    