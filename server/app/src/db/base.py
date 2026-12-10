from sqlalchemy.orm import DeclarativeBase
from datetime import datetime
from sqlalchemy import DateTime

class Base(DeclarativeBase):
    type_annotation_map = {
        datetime: DateTime(timezone=True)
    }
