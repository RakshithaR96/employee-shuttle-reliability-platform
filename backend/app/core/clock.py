from datetime import UTC, datetime


def utc_now() -> datetime:
    """Current time in UTC. Injected as a dependency so tests can control it."""
    return datetime.now(UTC)
