from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class DriverCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=7, max_length=30, pattern=r"^\+?[0-9 \-]+$")
    employee_or_vendor_id: str | None = Field(default=None, max_length=100)


class DriverResponse(BaseModel):
    id: int
    name: str
    phone: str
    employee_or_vendor_id: str | None
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
