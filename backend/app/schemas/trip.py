import json
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import EventType, TripStatus


class TripCreate(BaseModel):
    schedule_id: int = Field(gt=0)
    service_date: date


class TripGenerate(BaseModel):
    service_date: date


class ArrivalCheck(BaseModel):
    """A single location reading, sent only when the driver taps Arrived."""

    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class TripCompletion(BaseModel):
    passenger_count: int | None = Field(default=None, ge=0)


class TripCancellation(BaseModel):
    reason: str | None = Field(default=None, max_length=300)


class TripResponse(BaseModel):
    id: int
    schedule_id: int
    service_date: date
    status: TripStatus
    passenger_count: int
    actual_arrival_at: datetime | None
    actual_departure_at: datetime | None
    completed_at: datetime | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TripEventResponse(BaseModel):
    id: int
    trip_id: int
    event_type: EventType
    occurred_at: datetime
    latitude: float | None
    longitude: float | None
    location_verified: bool
    details: dict[str, object] | None = Field(
        default=None, validation_alias="metadata_json"
    )

    model_config = ConfigDict(from_attributes=True)

    @field_validator("details", mode="before")
    @classmethod
    def _parse_details(cls, value: object) -> object:
        return json.loads(value) if isinstance(value, str) else value
