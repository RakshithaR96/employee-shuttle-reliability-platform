from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

Latitude = Annotated[float, Field(ge=-90, le=90)]
Longitude = Annotated[float, Field(ge=-180, le=180)]


class RouteCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    pickup_name: str = Field(min_length=1, max_length=120)
    pickup_latitude: Latitude
    pickup_longitude: Longitude
    destination_name: str = Field(min_length=1, max_length=120)
    destination_latitude: Latitude
    destination_longitude: Longitude
    # Radius used for event-based arrival checks (not continuous tracking).
    geofence_radius_meters: int = Field(default=150, ge=10, le=2000)


class RouteResponse(BaseModel):
    id: int
    name: str
    pickup_name: str
    pickup_latitude: float
    pickup_longitude: float
    destination_name: str
    destination_latitude: float
    destination_longitude: float
    geofence_radius_meters: int
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
