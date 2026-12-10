from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from src.db.errors import SyncConflictError
from src.db.users import usn_step
from src.models import Habit
from src.schemas.habit import HabitCreate, HabitUpdate


def create_habit(db: Session, owner_id: int, data: HabitCreate) -> Habit:
    values = data.model_dump()
    statement = (
        insert(Habit).values(user_id=owner_id, usn=usn_step(db, owner_id), **values)
        .on_conflict_do_nothing(constraint="uq_habits_user_client")
        .returning(Habit)
    )
    habit = db.scalars(statement).one_or_none()
    if habit is not None:
        return habit
    habit = db.scalars(
        select(Habit).where(Habit.user_id == owner_id, Habit.client_id == data.client_id)
        .execution_options(populate_existing=True)
    ).one_or_none()
    if habit is None or any(getattr(habit, key) != value for key, value in values.items()):
        raise SyncConflictError("Habit client_id is already in use")
    return habit


def get_habit_by_id(db: Session, habit_id: int, *, owner_id: int) -> Habit | None:
    return db.scalar(select(Habit).where(Habit.id == habit_id, Habit.user_id == owner_id))


def list_habits_by_user_id(db: Session, owner_id: int) -> list[Habit]:
    return list(db.scalars(select(Habit).where(Habit.user_id == owner_id).order_by(Habit.id)))


def update_habit(
    db: Session, habit_id: int, data: HabitUpdate, *, owner_id: int
) -> Habit | None:
    habit = get_habit_by_id(db, habit_id, owner_id=owner_id)
    changes = data.model_dump(exclude_unset=True).items()
    if habit is None:
        return None
    for name, value in changes:
        setattr(habit, name, value)

    if changes:
        habit.usn = usn_step(db, owner_id)
    
    db.flush()
    return habit
