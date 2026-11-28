from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.deps import DbSession
from app.models.driver import Driver
from app.schemas.driver import DriverCreate, DriverResponse

router = APIRouter(prefix="/drivers", tags=["Drivers"])


@router.post("", response_model=DriverResponse, status_code=status.HTTP_201_CREATED)
def create_driver(payload: DriverCreate, db: DbSession) -> Driver:
    driver = Driver(**payload.model_dump())
    db.add(driver)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A driver with this phone number already exists.",
        ) from exc

    db.refresh(driver)
    return driver


@router.get("", response_model=list[DriverResponse])
def list_drivers(db: DbSession) -> list[Driver]:
    return list(db.scalars(select(Driver).order_by(Driver.id)).all())


@router.get("/{driver_id}", response_model=DriverResponse)
def get_driver(driver_id: int, db: DbSession) -> Driver:
    driver = db.get(Driver, driver_id)
    if driver is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Driver not found.",
        )
    return driver
