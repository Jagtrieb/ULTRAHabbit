from typing import Annotated

from pydantic import BaseModel, Field, NonNegativeInt


Priority = Annotated[int, Field(ge=0, le=3)]


class StatisticsRead(BaseModel):
    total: NonNegativeInt
    completed: NonNegativeInt
    uncompleted: NonNegativeInt
    completion_rate: float = Field(ge=0, le=100)
    priority_distribution: dict[Priority, NonNegativeInt]
