from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from src.db.errors import SyncConflictError
from src.db.habits import get_habit_by_id
from src.models import Checkin, Habit
from src.schemas.checkin import CheckinCreate
from src.db.users import usn_step


def create_checkin(
    db: Session, habit_id: int, data: CheckinCreate, *, owner_id: int
) -> Checkin | None:
    if get_habit_by_id(db, habit_id, owner_id=owner_id) is None:
        return None
    values = data.model_dump()
    statement = (
        insert(Checkin).values(habit_id=habit_id, usn=usn_step(db, owner_id),**values)
        .on_conflict_do_nothing(constraint="uq_checkins_client_id")
        .returning(Checkin)
    )
    checkin = db.scalars(statement).one_or_none()
    if checkin is not None:
        return checkin
    checkin = db.scalars(
        select(Checkin).where(Checkin.habit_id == habit_id, Checkin.client_id == data.client_id)
        .execution_options(populate_existing=True)
    ).one_or_none()
    if checkin is None or any(getattr(checkin, key) != value for key, value in values.items()):
        raise SyncConflictError("Checkin client_id is already in use")
    return checkin


def get_checkin_by_id(db: Session, checkin_id: int, *, owner_id: int) -> Checkin | None:
    return db.scalar(
        select(Checkin).join(Checkin.habit)
        .where(Checkin.id == checkin_id, Habit.user_id == owner_id)
    )


def list_checkins_by_habit_id(db: Session, habit_id: int, *, owner_id: int) -> list[Checkin]:
    return list(db.scalars(
        select(Checkin).join(Checkin.habit)
        .where(Checkin.habit_id == habit_id, Habit.user_id == owner_id)
        .order_by(Checkin.id)
    ))
