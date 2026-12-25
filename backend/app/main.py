import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI

from app.api.health import router as health_router
from app.api.routers.analytics import router as analytics_router
from app.api.routers.cabs import router as cabs_router
from app.api.routers.drivers import router as drivers_router
from app.api.routers.employees import router as employees_router
from app.api.routers.events import router as events_router
from app.api.routers.exceptions import router as exceptions_router
from app.api.routers.incidents import router as incidents_router
from app.api.routers.notifications import router as notifications_router
from app.api.routers.routes import router as routes_router
from app.api.routers.schedules import router as schedules_router
from app.api.routers.trips import router as trips_router
from app.core import settings
from app.core.clock import utc_now
from app.db.session import SessionLocal
from app.services.scheduler import run_periodically


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Run the reliability checks in the background while the app is up."""
    task = None
    interval = settings.RELIABILITY_CHECK_INTERVAL_SECONDS
    if interval > 0:
        task = asyncio.create_task(run_periodically(interval, SessionLocal, utc_now))
    yield
    if task is not None:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


# The database schema is managed by Alembic (`alembic upgrade head`), not
# created at startup.
app = FastAPI(
    title="Employee Shuttle Reliability Platform API",
    version="1.0.0",
    description="Privacy-preserving shuttle scheduling and reliability platform.",
    lifespan=lifespan,
)

app.include_router(health_router, prefix="/api")
app.include_router(analytics_router, prefix="/api")
app.include_router(cabs_router, prefix="/api")
app.include_router(drivers_router, prefix="/api")
app.include_router(employees_router, prefix="/api")
app.include_router(events_router, prefix="/api")
app.include_router(routes_router, prefix="/api")
app.include_router(schedules_router, prefix="/api")
app.include_router(trips_router, prefix="/api")
app.include_router(exceptions_router, prefix="/api")
app.include_router(incidents_router, prefix="/api")
app.include_router(notifications_router, prefix="/api")


if settings.FRONTEND_DIST:
    # Demo image: the API also serves the built web app (see app/web.py).
    from pathlib import Path

    from app.web import mount_frontend

    mount_frontend(app, Path(settings.FRONTEND_DIST))
else:

    @app.get("/")
    def root() -> dict[str, str]:
        return {
            "service": "employee-shuttle-reliability-platform",
            "status": "running",
            "version": app.version,
        }
