from datetime import datetime

from sqlalchemy import (
    Boolean, CheckConstraint, DateTime, Float, ForeignKey, Index, Integer,
    String, Text, UniqueConstraint, false,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.base import Base
from src.models.sync import SyncedRecord
from src.models.task_dependency import TaskDependency


class Task(SyncedRecord, Base):
    __tablename__ = "tasks"
    __table_args__ = (
        UniqueConstraint("user_id", "client_id", name="uq_tasks_user_client"),
        CheckConstraint("priority BETWEEN 0 AND 3", name="ck_tasks_priority"),
        Index("ix_tasks_user_usn", "user_id", "usn"),
    )

    category_id: Mapped[int] = mapped_column(ForeignKey("board_categories.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    status: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    priority: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    position: Mapped[float] = mapped_column(Float)
    deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    dependency_links: Mapped[list[TaskDependency]] = relationship(
        foreign_keys=[TaskDependency.task_id], order_by=TaskDependency.depends_on_id,
        lazy="selectin", cascade="all, delete-orphan",
    )

    @property
    def dependency_ids(self) -> list[int]:
        return [link.depends_on_id for link in self.dependency_links]

    @dependency_ids.setter
    def dependency_ids(self, ids: list[int]) -> None:
        self.dependency_links = [TaskDependency(depends_on_id=i) for i in ids]
