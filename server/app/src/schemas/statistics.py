from pydantic import BaseModel, Field, NonNegativeInt


class StatisticsRead(BaseModel):
    total: NonNegativeInt
    completed: NonNegativeInt
    uncompleted: NonNegativeInt
    completion_rate: float = Field(ge=0, le=100)
    priority_distribution: dict[int, NonNegativeInt]
