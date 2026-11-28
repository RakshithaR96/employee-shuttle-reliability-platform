from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.api.deps import DbSession
from app.models.cab import Cab
from app.models.driver import Driver
from app.models.route import Route
from app.models.schedule import Schedule
from app.schemas.schedule import ScheduleCreate, ScheduleResponse

router = APIRouter(prefix="/schedules", tags=["Schedules"])


def _require_active(
    db: DbSession, model: type[Cab | Driver | Route], record_id: int, label: str
) -> None:
    record = db.get(model, record_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"{label} {record_id} does not exist.",
        )
    if not record.is_active:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"{label} {record_id} is inactive.",
        )


@router.post("", response_model=ScheduleResponse, status_code=status.HTTP_201_CREATED)
def create_schedule(payload: ScheduleCreate, db: DbSession) -> Schedule:
    _require_active(db, Route, payload.route_id, "Route")
    _require_active(db, Cab, payload.cab_id, "Cab")
    _require_active(db, Driver, payload.driver_id, "Driver")

    schedule = Schedule(**payload.model_dump())
    db.add(schedule)
    db.commit()
    db.refresh(schedule)
    return schedule


@router.get("", response_model=list[ScheduleResponse])
def list_schedules(db: DbSession, route_id: int | None = None) -> list[Schedule]:
    statement = select(Schedule).order_by(Schedule.scheduled_departure, Schedule.id)
    if route_id is not None:
        statement = statement.where(Schedule.route_id == route_id)
    return list(db.scalars(statement).all())


@router.get("/{schedule_id}", response_model=ScheduleResponse)
def get_schedule(schedule_id: int, db: DbSession) -> Schedule:
    schedule = db.get(Schedule, schedule_id)
    if schedule is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Schedule not found.",
        )
    return schedule
