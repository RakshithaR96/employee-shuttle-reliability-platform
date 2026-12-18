from fastapi import FastAPI

from app.api.health import router as health_router
from app.api.routers.cabs import router as cabs_router
from app.api.routers.drivers import router as drivers_router
from app.api.routers.employees import router as employees_router
from app.api.routers.events import router as events_router
from app.api.routers.exceptions import router as exceptions_router
from app.api.routers.notifications import router as notifications_router
from app.api.routers.routes import router as routes_router
from app.api.routers.schedules import router as schedules_router
from app.api.routers.trips import router as trips_router

# The database schema is managed by Alembic (`alembic upgrade head`), not
# created at startup.
app = FastAPI(
    title="Employee Shuttle Reliability Platform API",
    version="0.2.0",
    description="Privacy-preserving shuttle scheduling and reliability platform.",
)

app.include_router(health_router, prefix="/api")
app.include_router(cabs_router, prefix="/api")
app.include_router(drivers_router, prefix="/api")
app.include_router(employees_router, prefix="/api")
app.include_router(events_router, prefix="/api")
app.include_router(routes_router, prefix="/api")
app.include_router(schedules_router, prefix="/api")
app.include_router(trips_router, prefix="/api")
app.include_router(exceptions_router, prefix="/api")
app.include_router(notifications_router, prefix="/api")


@app.get("/")
def root() -> dict[str, str]:
    return {
        "service": "employee-shuttle-reliability-platform",
        "status": "running",
        "version": app.version,
    }
