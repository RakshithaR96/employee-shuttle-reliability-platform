from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.enums import Audience, NotificationKind


class NotificationResponse(BaseModel):
    id: int
    trip_id: int
    trip_event_id: int
    audience: Audience
    employee_id: int | None
    kind: NotificationKind
    message: str
    created_at: datetime
    read_at: datetime | None

    model_config = ConfigDict(from_attributes=True)
