from sqlalchemy import Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base
from src.models.sync import SyncedRecord


class Board(SyncedRecord, Base):
    __tablename__ = "boards"
    __table_args__ = (
        UniqueConstraint("user_id", "client_id", name="uq_boards_user_client"),
        Index("ix_boards_user_usn", "user_id", "usn"),
    )

    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
