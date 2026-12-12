from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from src.db.config import settings

engine = create_engine(
    settings.database_url, pool_pre_ping=True, isolation_level="READ COMMITTED"
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db():
    """FastAPI dependency yielding one database session per request."""
    db: Session = SessionLocal()
    try:
        yield db
    finally:
        db.close()
