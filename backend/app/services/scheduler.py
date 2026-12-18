"""Run the reliability rules automatically, so alerts fire without anyone
pressing "Run reliability checks".

The FastAPI app starts `run_periodically` on startup (see app/main.py) when
RELIABILITY_CHECK_INTERVAL_SECONDS > 0. Each pass evaluates today and
yesterday in the service timezone: yesterday's late-evening trips can still
need a "trip not completed" alert after midnight. `evaluate` is idempotent,
so overlapping runs or several app instances only repeat no-op checks.
"""

import asyncio
import logging
from collections.abc import Callable
from datetime import date, datetime, timedelta

from sqlalchemy.orm import Session

from app.core.settings import SERVICE_TIMEZONE
from app.services.exceptions import evaluate

log = logging.getLogger(__name__)


def service_dates(now: datetime) -> list[date]:
    """Yesterday and today in the service timezone."""
    today = now.astimezone(SERVICE_TIMEZONE).date()
    return [today - timedelta(days=1), today]


def run_checks_once(session_factory: Callable[[], Session], now: datetime) -> int:
    """One sweep; returns how many new exceptions were raised."""
    raised = 0
    with session_factory() as db:
        for service_date in service_dates(now):
            raised += len(evaluate(db, service_date, now))
    return raised


async def run_periodically(
    interval_seconds: float,
    session_factory: Callable[[], Session],
    clock: Callable[[], datetime],
) -> None:
    """Sweep forever; a failed sweep is logged and retried next interval."""
    while True:
        try:
            raised = await asyncio.to_thread(run_checks_once, session_factory, clock())
            if raised:
                log.info("Reliability checks raised %d new exception(s)", raised)
        except Exception:
            log.exception("Reliability checks failed; retrying next interval")
        await asyncio.sleep(interval_seconds)
