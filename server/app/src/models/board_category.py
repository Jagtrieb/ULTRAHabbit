from sqlalchemy import Float, ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base
from src.models.sync import SyncedRecord


class BoardCategory(SyncedRecord, Base):
    __tablename__ = "board_categories"
    __table_args__ = (
        UniqueConstraint("user_id", "client_id", name="uq_board_categories_user_client"),
        Index("ix_board_categories_user_usn", "user_id", "usn"),
        Index(
            "uq_board_categories_active_board_name", "board_id", "name",
            unique=True, postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    board_id: Mapped[int] = mapped_column(
        ForeignKey("boards.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(100))
    position: Mapped[float] = mapped_column(Float)
