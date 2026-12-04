from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import jwt
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from src.db.config import settings
from src.models import User
from src.routers.dependencies import AUDIENCE, DB, CurrentUser, dummy_hash, passwords, unauthorized
from src.schemas import UserCreate, UserRead

router = APIRouter()


class Login(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


@router.post("/auth/register", response_model=UserRead, status_code=201, tags=["auth"])
def register(body: UserCreate, db: DB):
    try:
        ZoneInfo(body.timezone)
    except (ZoneInfoNotFoundError, ValueError):
        raise HTTPException(422, "Use an IANA timezone, e.g. Europe/Moscow") from None
    user = User(
        username=body.username, email=body.email.lower(),
        password_hash=passwords.hash(body.password), timezone=body.timezone,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Username or email is already in use") from None
    db.refresh(user)
    return user


@router.post("/auth/login", response_model=Token, tags=["auth"])
def login(body: Login, db: DB):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    valid = passwords.verify(body.password, user.password_hash if user else dummy_hash)
    if not valid or user is None:
        raise unauthorized()
    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {"sub": str(user.id), "iat": now, "exp": now + timedelta(hours=1), "aud": AUDIENCE},
        settings.jwt_secret.get_secret_value(), algorithm="HS256",
    )
    return Token(access_token=token)


@router.get("/users/me", response_model=UserRead, tags=["auth"])
def me(user: CurrentUser):
    return user
