from datetime import date

from fastapi import APIRouter, HTTPException, status

from app.api.deps import DbSession
from app.schemas.analytics import AnalyticsResponse
from app.services import analytics as service

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get(
    "",
    response_model=AnalyticsResponse,
    summary="Reliability metrics for a date range: overall, per day, route, driver",
)
def get_analytics(db: DbSession, start: date, end: date) -> AnalyticsResponse:
    try:
        report = service.build_report(db, start, end)
    except service.AnalyticsRangeError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    return AnalyticsResponse.from_report(report)
