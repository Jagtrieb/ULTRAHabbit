from datetime import datetime
from enum import Enum as PythonEnum
from uuid import UUID, uuid4

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.base import Base


class HabitType(str, PythonEnum):
    POSITIVE = "positive"
    NEGATIVE = "negative"


class Habit(Base):
    __tablename__ = "habits"
    __table_args__ = (
        UniqueConstraint("user_id", "client_id", name="uq_habits_user_client"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), default=uuid4)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(200))
    type: Mapped[HabitType] = mapped_column(
        Enum(
            HabitType,
            name="habit_type",
            native_enum=True,
            values_callable=lambda enum_type: [item.value for item in enum_type],
        )
    )
    description: Mapped[str] = mapped_column(Text)
    target_value: Mapped[int | None] = mapped_column(Integer, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    priority: Mapped[int] = mapped_column(Integer, default=0)
    is_pinned: Mapped[bool] = mapped_column(Boolean, default=False)
    usn: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    
    user: Mapped["User"] = relationship(back_populates="habits")
    checkins: Mapped[list["Checkin"]] = relationship(
        back_populates="habit", cascade="all, delete-orphan"
    )
