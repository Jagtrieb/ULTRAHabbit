import os

from dotenv import find_dotenv, load_dotenv
from sqlalchemy import create_engine, inspect

import src.models
from src.db.base import Base

load_dotenv(find_dotenv(), override=True)


def init_db(engine):
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


if __name__ == "__main__":
    engine = create_engine(os.getenv("DATABASE_URL"))
    init_db(engine)
    print("в БД:", sorted(inspect(engine).get_table_names()))