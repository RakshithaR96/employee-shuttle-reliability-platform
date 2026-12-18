from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.deps import DbSession
from app.models.employee import Employee
from app.models.route import Route
from app.models.subscription import RouteSubscription
from app.schemas.employee import EmployeeCreate, EmployeeResponse
from app.schemas.route import RouteResponse

router = APIRouter(prefix="/employees", tags=["Employees"])


@router.post("", response_model=EmployeeResponse, status_code=status.HTTP_201_CREATED)
def create_employee(payload: EmployeeCreate, db: DbSession) -> Employee:
    employee = Employee(**payload.model_dump())
    db.add(employee)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An employee with this code or email already exists.",
        ) from exc
    db.refresh(employee)
    return employee


@router.get("", response_model=list[EmployeeResponse])
def list_employees(db: DbSession) -> list[Employee]:
    return list(db.scalars(select(Employee).order_by(Employee.id)).all())


def _get_employee(db: DbSession, employee_id: int) -> Employee:
    employee = db.get(Employee, employee_id)
    if employee is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found.",
        )
    return employee


@router.get("/{employee_id}", response_model=EmployeeResponse)
def get_employee(employee_id: int, db: DbSession) -> Employee:
    return _get_employee(db, employee_id)


@router.get("/{employee_id}/routes", response_model=list[RouteResponse])
def list_employee_routes(employee_id: int, db: DbSession) -> list[Route]:
    """The routes this employee subscribes to."""
    _get_employee(db, employee_id)
    statement = (
        select(Route)
        .join(RouteSubscription, RouteSubscription.route_id == Route.id)
        .where(RouteSubscription.employee_id == employee_id)
        .order_by(Route.id)
    )
    return list(db.scalars(statement).all())
