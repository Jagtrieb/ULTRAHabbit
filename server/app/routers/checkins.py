from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import AwareDatetime, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from src.models import Checkin
from src.routers.dependencies import DB, CurrentUser, PathID, date_filter, owned_habit
from src.schemas import CheckinCreate, CheckinRead

router = APIRouter()


I32 = Annotated[int, Field(ge=-2147483648, le=2147483647)]


class NewCheckin(CheckinCreate):
    value: I32
    occurred_at: AwareDatetime


@router.get("/habits/{habit_id}/checkins", response_model=list[CheckinRead], tags=["checkins"])
def list_checkins(
    habit_id: PathID, db: DB, user: CurrentUser,
    from_date: date | None = None, to_date: date | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0, le=2147483647)] = 0,
):
    owned_habit(db, user, habit_id)
    query = date_filter(select(Checkin).where(Checkin.habit_id == habit_id), from_date, to_date)
    return db.scalars(query.order_by(Checkin.occurred_at.desc(), Checkin.id.desc())
                      .limit(limit).offset(offset)).all()


@router.post("/habits/{habit_id}/checkins", response_model=CheckinRead, status_code=201,
          tags=["checkins"], responses={200: {"model": CheckinRead, "description": "Already synced"}})
def create_checkin(habit_id: PathID, body: NewCheckin, db: DB, user: CurrentUser, response: Response):
    owned_habit(db, user, habit_id)
    checkin = Checkin(habit_id=habit_id, **body.model_dump())
    db.add(checkin)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(Checkin).where(
            Checkin.habit_id == habit_id, Checkin.client_id == body.client_id,
        ))
        if existing is not None:
            response.status_code = 200
            return existing
        raise HTTPException(409, "Check-in conflicts with current data") from None
    db.refresh(checkin)
    return checkin


@router.delete("/habits/{habit_id}/checkins/{checkin_id}", status_code=204, tags=["checkins"])
def delete_checkin(habit_id: PathID, checkin_id: PathID, db: DB, user: CurrentUser):
    owned_habit(db, user, habit_id)
    checkin = db.scalar(select(Checkin).where(Checkin.id == checkin_id, Checkin.habit_id == habit_id))
    if checkin is None:
        raise HTTPException(404, "Check-in not found")
    db.delete(checkin)
    db.commit()
    return Response(status_code=204)
