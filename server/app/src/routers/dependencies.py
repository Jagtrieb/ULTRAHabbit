from datetime import date
from typing import Annotated

from fastapi import Depends, HTTPException, Path
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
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

passwords = PasswordHash.recommended() #Убрать


dummy_hash = passwords.hash("not-a-real-user") #Убрать


AUDIENCE = "ultrahabbit" 


PathID = Annotated[int, Path(gt=0, le=2147483647)]


def unauthorized():
    return HTTPException(401, "Invalid credentials", headers={"WWW-Authenticate": "Bearer"})

bearer = HTTPBearer(auto_error=False)

def current_user(
    db: DB, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
) -> User:
    if credentials is None:
        raise unauthorized()

    token = get_active_token(db, raw_token=credentials.credentials)
    if token is None:
        raise unauthorized()
    user = get_user_by_id(db, token.user_id)
    if user is None:
        raise unauthorized()
    return user

CurrentUser = Annotated[User, Depends(current_user)]