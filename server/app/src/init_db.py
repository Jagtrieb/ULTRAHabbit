"""Create missing tables without resetting the existing database."""
import src.models
from src.db.base import Base
from src.db.session import engine


def init_db():
    Base.metadata.create_all(engine)


if __name__ == "__main__":
    init_db()
