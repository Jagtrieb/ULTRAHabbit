from src.routers.dependencies import AUDIENCE, DB, CurrentUser, unauthorized
from src.schemas.user import UserCreate, UserRead
from src.schemas.auth import LoginRequest, TokenResponse

from src.auth.password import hash_password, verify_password, DUMMY_HASH

from src.db.tokens import create_token
from src.db.users import create_user, get_user_by_email

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, HTTPException
from sqlalchemy.exc import IntegrityError

router = APIRouter()


@router.post("/auth/register", response_model=UserRead, status_code=201, tags=["auth"])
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
        raise HTTPException(409, "Username or email is already in use") from None
    db.refresh(user)
    return user


@router.post("/auth/login", response_model=TokenResponse, tags=["auth"])
def login(body: LoginRequest, db: DB):
    user = get_user_by_email(db, email=body.email)
    valid = verify_password(user.password_hash if user else DUMMY_HASH, body.password)
    if not valid or user is None:
        raise unauthorized()
    raw_token, token = create_token(db, user_id=user.id, device_name=body.device_name)
    db.commit()
    return TokenResponse(token=raw_token, expires_at=token.expires_at)


@router.get("/users/me", response_model=UserRead, tags=["users"])
def me(user: CurrentUser):
    return user
