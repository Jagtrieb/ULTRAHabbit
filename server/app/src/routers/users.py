from src.schemas.user import UserRead, UserUpdate
from src.routers.dependencies import CurrentUser, DB

from src.db.users import update_user, get_user_by_id

from fastapi import APIRouter, HTTPException
from sqlalchemy.exc import IntegrityError

router = APIRouter(prefix="/users", tags=["users"])

@router.get("/me", response_model=UserRead)
def me(user: CurrentUser):
    return user

@router.patch("/me", response_model=UserRead, status_code=200)
def update_profile(user: CurrentUser, body: UserUpdate, db: DB):
    try:
        updated_profile = update_user(db, user.id, body)
        if updated_profile is None:
                raise HTTPException(404, "No such user")
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Email is already in use")

    return updated_profile
    
