from pydantic import BaseModel, ConfigDict

from src.schemas.sync import DatabaseId


class TaskDependencyCreate(BaseModel):
    depends_on_id: DatabaseId


class TaskDependencyRead(TaskDependencyCreate):
    model_config = ConfigDict(from_attributes=True)

    task_id: DatabaseId
