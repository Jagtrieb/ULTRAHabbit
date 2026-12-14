from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint, Boolean, false
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base
from src.models.sync import SyncedRecord


class Task(SyncedRecord, Base):
    __tablename__ = "tasks"
    __table_args__ = (
        UniqueConstraint("user_id", "client_id", name="uq_tasks_user_client"),
        Index("ix_tasks_user_usn", "user_id", "usn"),
    )

    category_id: Mapped[int] = mapped_column(ForeignKey("board_categories.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    status: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    priority: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    position: Mapped[float] = mapped_column(Float)
    deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
