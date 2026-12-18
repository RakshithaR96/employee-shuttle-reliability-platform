import os
from zoneinfo import ZoneInfo

# Built web app to serve from the API process (demo image); unset = API only.
FRONTEND_DIST = os.getenv("FRONTEND_DIST") or None

# Timezone that schedules' wall-clock departure times are expressed in.
SERVICE_TIMEZONE = ZoneInfo(os.getenv("SERVICE_TIMEZONE", "Asia/Kolkata"))

# How often the app runs the reliability rules by itself; 0 turns it off
# (then only POST /api/exceptions/evaluate runs them).
RELIABILITY_CHECK_INTERVAL_SECONDS = float(
    os.getenv("RELIABILITY_CHECK_INTERVAL_SECONDS", "60")
)

# Reliability rule thresholds, in minutes relative to the scheduled departure.
# The per-schedule check-in threshold lives on Schedule; these apply globally.

# Arrival this long after the scheduled departure counts as late.
LATE_ARRIVAL_GRACE_MINUTES = int(os.getenv("LATE_ARRIVAL_GRACE_MINUTES", "2"))

# No arrival by this long after the scheduled departure: the pickup is missed.
MISSED_PICKUP_AFTER_MINUTES = int(os.getenv("MISSED_PICKUP_AFTER_MINUTES", "15"))

# A late arrival this many minutes after departure is escalated to HR.
SIGNIFICANT_DELAY_MINUTES = int(os.getenv("SIGNIFICANT_DELAY_MINUTES", "10"))

# A departed trip not completed this long after departure is flagged.
TRIP_COMPLETION_TIMEOUT_MINUTES = int(
    os.getenv("TRIP_COMPLETION_TIMEOUT_MINUTES", "120")
)
