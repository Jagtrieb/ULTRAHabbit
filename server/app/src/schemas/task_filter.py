from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from src.schemas.sync import DatabaseId


class TaskFilter(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    status: bool | None = None
    priorities: list[Annotated[int, Field(ge=0, le=3)]] = Field(default_factory=list, alias="priority")
    tag_ids: list[DatabaseId] = Field(default_factory=list, alias="tag_id")
    deadline_from: date | None = None
    deadline_to: date | None = None
    search: str = ""
    search_algorithm: Literal["linear", "binary"] = "linear"
    sort_by: Literal["priority", "deadline", "title"] | None = None
    sort_algorithm: Literal["merge", "quick", "insertion"] = "merge"
    order: Literal["asc", "desc"] = "asc"
