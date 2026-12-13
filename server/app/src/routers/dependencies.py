from datetime import date
from typing import Annotated

from fastapi import Depends, HTTPException, Path
from fastapi.security import APIKeyCookie
from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from src.db.config import settings
from src.db.session import get_db
from src.models import User
from src.db.tokens import get_active_token
from src.db.users import get_user_by_id


########################################################################################################################
########################################################################################################################

#                                                   НА РЕВЬЮ

########################################################################################################################
########################################################################################################################

DB = Annotated[Session, Depends(get_db)]

cookie_scheme = APIKeyCookie(name="access_token", auto_error=False)

AUDIENCE = "ultrahabbit" 


PathID = Annotated[int, Path(gt=0, le=2147483647)]


def unauthorized():
    return cookie_scheme.make_not_authenticated_error()

def current_user(
    db: DB, access_token: Annotated[str | None, Depends(cookie_scheme)]
) -> User:
    if access_token is None:
        raise unauthorized()

    token = get_active_token(db, raw_token=access_token)
    if token is None:
        raise unauthorized()
    user = get_user_by_id(db, token.user_id)
    if user is None:
        raise unauthorized()
    return user

CurrentUser = Annotated[User, Depends(current_user)]