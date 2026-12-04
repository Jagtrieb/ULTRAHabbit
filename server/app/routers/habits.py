from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query, Response
from pydantic import AwareDatetime, BaseModel, Field, model_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from src.models import Checkin, Habit, HabitType
from src.routers.dependencies import DB, CurrentUser, PathID, date_filter, owned_habit
from src.schemas import HabitCreate, HabitRead

router = APIRouter()


I32 = Annotated[int, Field(ge=-2147483648, le=2147483647)]


PositiveI32 = Annotated[int, Field(gt=0, le=2147483647)]


Title = Annotated[str, Field(min_length=1, max_length=200)]


class NewHabit(HabitCreate):
    started_at: AwareDatetime
    target_value: PositiveI32 | None = None
    priority: I32 = 0


class HabitPatch(BaseModel):
    title: Title | None = None
    type: HabitType | None = None
    description: str | None = None
    target_value: PositiveI32 | None = None
    started_at: AwareDatetime | None = None
    priority: I32 | None = None
    is_pinned: bool | None = None

    @model_validator(mode="after")
    def forbid_null_for_required_columns(self):
        for key in self.model_fields_set - {"target_value"}:
            if getattr(self, key) is None:
                raise ValueError(f"{key} cannot be null")
        return self


class HabitStats(BaseModel):
    checkin_count: int
    total_value: int


@router.get("/habits", response_model=list[HabitRead], tags=["habits"])
def list_habits(
    db: DB, user: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0, le=2147483647)] = 0,
):
    return db.scalars(
        select(Habit).where(Habit.user_id == user.id)
        .order_by(Habit.is_pinned.desc(), Habit.priority.desc(), Habit.id)
        .limit(limit).offset(offset)
    ).all()


@router.post("/habits", response_model=HabitRead, status_code=201, tags=["habits"],
          responses={200: {"model": HabitRead, "description": "Already synced"}})
def create_habit(body: NewHabit, db: DB, user: CurrentUser, response: Response):
    habit = Habit(user_id=user.id, **body.model_dump())
    db.add(habit)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(
            select(Habit).where(Habit.user_id == user.id, Habit.client_id == body.client_id)
        )
        if existing is None:
            raise
        response.status_code = 200
        return existing
    db.refresh(habit)
    return habit


@router.get("/habits/{habit_id}", response_model=HabitRead, tags=["habits"])
def get_habit(habit_id: PathID, db: DB, user: CurrentUser):
    return owned_habit(db, user, habit_id)


@router.patch("/habits/{habit_id}", response_model=HabitRead, tags=["habits"])
def update_habit(habit_id: PathID, body: HabitPatch, db: DB, user: CurrentUser):
    habit = owned_habit(db, user, habit_id)
    for key, value in body.model_dump(exclude_unset=True).items():
        setattr(habit, key, value)
    db.commit()
    db.refresh(habit)
    return habit


@router.delete("/habits/{habit_id}", status_code=204, tags=["habits"])
def delete_habit(habit_id: PathID, db: DB, user: CurrentUser):
    db.delete(owned_habit(db, user, habit_id))
    db.commit()
    return Response(status_code=204)


@router.get("/habits/{habit_id}/stats", response_model=HabitStats, tags=["habits"])
def habit_stats(
    habit_id: PathID, db: DB, user: CurrentUser,
    from_date: date | None = None, to_date: date | None = None,
):
    owned_habit(db, user, habit_id)
    query = select(func.count(Checkin.id), func.coalesce(func.sum(Checkin.value), 0)).where(
        Checkin.habit_id == habit_id
    )
    count, total = db.execute(date_filter(query, from_date, to_date)).one()
    return HabitStats(checkin_count=count, total_value=total)
