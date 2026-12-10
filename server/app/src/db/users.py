from sqlalchemy import select, update
from sqlalchemy.orm import Session

from src.models import User
from src.schemas.user import UserProfile, UserUpdate

def usn_step(db: Session, user_id: int) -> int:
    return db.execute(
        update(User).where(User.id == user_id).values(User.usn + 1).returning(User.usn)
    ).scalar_one()

def create_user(
    db: Session, *, username: str, email: str, password_hash: str, timezone: str = "UTC"
) -> User:
    user = User(username=username, email=email, password_hash=password_hash, timezone=timezone)
    db.add(user)
    db.flush()
    return user


def get_user_by_id(db: Session, user_id: int) -> User | None:
    return db.get(User, user_id)

def get_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email.lower()))

def get_user_profile(db: Session, owner_id: int) -> UserProfile | None:
    row = db.execute(
        select(User.username, User.email, User.timezone).where(User.id == owner_id)
    ).mappings().one_or_none()
    return None if row is None else UserProfile.model_validate(row)


def update_user(db: Session, owner_id: int, data: UserUpdate) -> User | None:
    user = get_user_by_id(db, owner_id)
    if user is None:
        return None
    for name, value in data.model_dump(exclude_unset=True).items():
        setattr(user, name, value)
    db.flush()
    return user
