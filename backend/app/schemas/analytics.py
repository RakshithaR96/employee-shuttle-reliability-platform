from datetime import date

from pydantic import BaseModel

from app.services.analytics import Report


class Metrics(BaseModel):
    trips: int
    operated: int
    cancelled: int
    completed: int
    missed: int
    missed_pct: float | None
    on_time_departure_pct: float | None
    on_time_arrival_pct: float | None
    avg_delay_minutes: float | None
    checkin_compliance_pct: float | None
    early_departure_attempts: int
    incidents: int
    open_incidents: int


class DayMetrics(Metrics):
    date: date


class GroupMetrics(Metrics):
    id: int
    name: str


class AnalyticsResponse(BaseModel):
    start: date
    end: date
    summary: Metrics
    daily: list[DayMetrics]
    by_route: list[GroupMetrics]
    by_driver: list[GroupMetrics]

    @classmethod
    def from_report(cls, report: Report) -> "AnalyticsResponse":
        def groups(tallies: dict, names: dict[int, str]) -> list[GroupMetrics]:
            return sorted(
                (
                    GroupMetrics(id=key, name=names.get(key, f"#{key}"), **t.metrics())
                    for key, t in tallies.items()
                ),
                key=lambda g: g.name,
            )

        return cls(
            start=report.start,
            end=report.end,
            summary=Metrics(**report.summary.metrics()),
            daily=[DayMetrics(date=d, **t.metrics()) for d, t in report.daily.items()],
            by_route=groups(report.by_route, report.route_names),
            by_driver=groups(report.by_driver, report.driver_names),
        )
