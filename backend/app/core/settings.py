import os
from zoneinfo import ZoneInfo

# Timezone that schedules' wall-clock departure times are expressed in.
SERVICE_TIMEZONE = ZoneInfo(os.getenv("SERVICE_TIMEZONE", "Asia/Kolkata"))
