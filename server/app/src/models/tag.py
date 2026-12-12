from sqlalchemy import CheckConstraint, Index, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base
from src.models.sync import SyncedRecord


class Tag(SyncedRecord, Base):
    __tablename__ = "tags"
    __table_args__ = (
        UniqueConstraint("user_id", "client_id", name="uq_tags_user_client"),
        Index("ix_tags_user_usn", "user_id", "usn"),
        Index(
            "uq_tags_active_user_name", "user_id", "name",
            unique=True, postgresql_where=text("deleted_at IS NULL"),
        ),
        CheckConstraint("name = lower(name)", name="ck_tags_name_lowercase"),
    )

    name: Mapped[str] = mapped_column(String(50))
