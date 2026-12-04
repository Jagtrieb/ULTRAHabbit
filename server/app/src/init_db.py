"""Initialize an empty development database; this is not a migration tool."""
from src.db.base import Base
from src.db.session import engine
import src.models  # Register models in Base.metadata.


if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
