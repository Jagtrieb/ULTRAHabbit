from datetime import datetime

from pydantic import BaseModel, ConfigDict, AwareDatetime

class TokenRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    device_name: str
    created_at: AwareDatetime
    last_used_at: AwareDatetime | None
    expires_at: AwareDatetime