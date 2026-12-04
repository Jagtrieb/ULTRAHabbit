from datetime import date
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Path
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.db.config import settings
from src.db.session import get_db
from src.models import Checkin, Habit, User


DB = Annotated[Session, Depends(get_db)]


bearer = HTTPBearer(auto_error=False)


passwords = PasswordHash.recommended()


dummy_hash = passwords.hash("not-a-real-user")


AUDIENCE = "ultrahabbit"


PathID = Annotated[int, Path(gt=0, le=2147483647)]


def unauthorized():
    return HTTPException(401, "Invalid credentials", headers={"WWW-Authenticate": "Bearer"})


def current_user(
    db: DB, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
) -> User:
    if credentials is None:
        raise unauthorized()
    try:
        payload = jwt.decode(
            credentials.credentials, settings.jwt_secret.get_secret_value(),
            algorithms=["HS256"], audience=AUDIENCE,
            options={"require": ["sub", "exp", "iat", "aud"]},
        )
        user_id = int(payload["sub"])
        if not 0 < user_id <= 2147483647:
            raise ValueError
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise unauthorized() from None
    user = db.get(User, user_id)
    if user is None:
        raise unauthorized()
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def owned_habit(db: Session, user: User, habit_id: int) -> Habit:
    habit = db.scalar(select(Habit).where(Habit.id == habit_id, Habit.user_id == user.id))
    if habit is None:
        raise HTTPException(404, "Habit not found")
    return habit


def date_filter(query, from_date: date | None, to_date: date | None):
    if from_date and to_date and from_date > to_date:
        raise HTTPException(422, "from_date must not be after to_date")
    if from_date:
        query = query.where(Checkin.local_date >= from_date)
    if to_date:
        query = query.where(Checkin.local_date <= to_date)
    return query
