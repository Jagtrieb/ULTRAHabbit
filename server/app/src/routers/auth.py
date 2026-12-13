from src.routers.dependencies import AUDIENCE, DB, CurrentUser, unauthorized, cookie_scheme
from src.schemas.user import UserCreate, UserRead
from src.schemas.auth import LoginRequest

from src.auth.password import hash_password, verify_password, DUMMY_HASH

from src.db.tokens import create_token, revoke_token
from src.db.users import create_user, get_user_by_email

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, HTTPException, Response, Depends
from sqlalchemy.exc import IntegrityError
from typing import Annotated

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserRead, status_code=201)
def register(body: UserCreate, db: DB):
    try:
        ZoneInfo(body.timezone)
    except (ZoneInfoNotFoundError, ValueError):
        raise HTTPException(422, "Use an IANA timezone, e.g. Europe/Moscow") from None
    
    try:
        user = create_user(db, 
                    username=body.username,
                    email=body.email.lower(),
                    password_hash=hash_password(body.password),
                    timezone=body.timezone)
        db.commit()

    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Email is already in use") from None
    db.refresh(user)
    return user


@router.post("/login", status_code=204)
def login(body: LoginRequest, db: DB, response: Response):
    user = get_user_by_email(db, email=body.email)
    valid = verify_password(user.password_hash if user else DUMMY_HASH, body.password)
    if not valid or user is None:
        raise unauthorized()
    raw_token, token = create_token(db, user_id=user.id, device_name=body.device_name)
    db.commit()
    response.set_cookie(key="access_token", 
                        value=raw_token,
                        httponly=True,
                        samesite="lax",
                        expires=token.expires_at
                        )
    
@router.post("/logout", status_code=204)
def logout(cookies: Annotated[str | None, Depends(cookie_scheme)], db: DB, response: Response):
    if cookies:
        revoke_token(db, cookies)
        db.commit()
        response.delete_cookie(key="access_token")
    else:
        raise unauthorized()

            
