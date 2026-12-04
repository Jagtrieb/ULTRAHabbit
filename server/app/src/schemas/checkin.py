from datetime import date, datetime
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict


class CheckinCreate(BaseModel):
    client_id: UUID
    value: int
    note: str | None = None
    occurred_at: AwareDatetime
    local_date: date


class CheckinRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    habit_id: int
    value: int
    note: str | None
    client_id: UUID
    occurred_at: datetime
    local_date: date
    created_at: datetime
