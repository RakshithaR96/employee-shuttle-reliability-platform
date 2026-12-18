from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Notification(Base):
    """An in-app message about a trip, for HR or for one employee.

    HR notifications go to a shared HR inbox (employee_id is NULL); employee
    notifications go to each active subscriber of the trip's route.
    """

    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    trip_id: Mapped[int] = mapped_column(ForeignKey("trips.id"), index=True)
    trip_event_id: Mapped[int] = mapped_column(ForeignKey("trip_events.id"), index=True)
    audience: Mapped[str] = mapped_column(String(20), index=True)
    employee_id: Mapped[int | None] = mapped_column(
        ForeignKey("employees.id"), index=True
    )
    kind: Mapped[str] = mapped_column(String(40))
    message: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
