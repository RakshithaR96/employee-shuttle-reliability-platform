from datetime import datetime, time

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import TripDirection


class ScheduleCreate(BaseModel):
    route_id: int = Field(gt=0)
    cab_id: int = Field(gt=0)
    driver_id: int = Field(gt=0)
    direction: TripDirection
    scheduled_departure: time
    early_departure_tolerance_minutes: int = Field(default=2, ge=0, le=60)
    late_checkin_threshold_minutes: int = Field(default=5, ge=0, le=60)


class ScheduleResponse(BaseModel):
    id: int
    route_id: int
    cab_id: int
    driver_id: int
    direction: TripDirection
    scheduled_departure: time
    early_departure_tolerance_minutes: int
    late_checkin_threshold_minutes: int
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
