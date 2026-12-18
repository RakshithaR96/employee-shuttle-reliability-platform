from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.deps import DbSession
from app.models.employee import Employee
from app.models.route import Route
from app.models.subscription import RouteSubscription
from app.schemas.employee import EmployeeResponse, SubscriptionCreate
from app.schemas.route import RouteCreate, RouteResponse

router = APIRouter(prefix="/routes", tags=["Routes"])


@router.post("", response_model=RouteResponse, status_code=status.HTTP_201_CREATED)
def create_route(payload: RouteCreate, db: DbSession) -> Route:
    route = Route(**payload.model_dump())
    db.add(route)
    db.commit()
    db.refresh(route)
    return route


@router.get("", response_model=list[RouteResponse])
def list_routes(db: DbSession) -> list[Route]:
    return list(db.scalars(select(Route).order_by(Route.id)).all())


def _get_route(db: DbSession, route_id: int) -> Route:
    route = db.get(Route, route_id)
    if route is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Route not found.",
        )
    return route


@router.get("/{route_id}", response_model=RouteResponse)
def get_route(route_id: int, db: DbSession) -> Route:
    return _get_route(db, route_id)


# Subscribers are the employees who ride a route; they receive its trip
# notifications (trip confirmed, cab arrived, delays, cancellations).


@router.get("/{route_id}/subscribers", response_model=list[EmployeeResponse])
def list_subscribers(route_id: int, db: DbSession) -> list[Employee]:
    _get_route(db, route_id)
    statement = (
        select(Employee)
        .join(RouteSubscription, RouteSubscription.employee_id == Employee.id)
        .where(RouteSubscription.route_id == route_id)
        .order_by(Employee.id)
    )
    return list(db.scalars(statement).all())


@router.post(
    "/{route_id}/subscribers",
    response_model=EmployeeResponse,
    status_code=status.HTTP_201_CREATED,
)
def subscribe(route_id: int, payload: SubscriptionCreate, db: DbSession) -> Employee:
    _get_route(db, route_id)
    employee = db.get(Employee, payload.employee_id)
    if employee is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found.",
        )
    if not employee.is_active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Inactive employees cannot subscribe to a route.",
        )
    db.add(RouteSubscription(route_id=route_id, employee_id=employee.id))
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Employee is already subscribed to this route.",
        ) from exc
    return employee


@router.delete(
    "/{route_id}/subscribers/{employee_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def unsubscribe(route_id: int, employee_id: int, db: DbSession) -> Response:
    subscription = db.scalar(
        select(RouteSubscription).where(
            RouteSubscription.route_id == route_id,
            RouteSubscription.employee_id == employee_id,
        )
    )
    if subscription is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Subscription not found.",
        )
    db.delete(subscription)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
