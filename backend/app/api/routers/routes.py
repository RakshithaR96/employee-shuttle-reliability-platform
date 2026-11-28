from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.api.deps import DbSession
from app.models.route import Route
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


@router.get("/{route_id}", response_model=RouteResponse)
def get_route(route_id: int, db: DbSession) -> Route:
    route = db.get(Route, route_id)
    if route is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Route not found.",
        )
    return route
