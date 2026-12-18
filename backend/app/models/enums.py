from enum import StrEnum


class UserRole(StrEnum):
    EMPLOYEE = "employee"
    DRIVER = "driver"
    ADMIN = "admin"


class TripDirection(StrEnum):
    METRO_TO_OFFICE = "metro_to_office"
    OFFICE_TO_METRO = "office_to_metro"


class TripStatus(StrEnum):
    SCHEDULED = "scheduled"
    DRIVER_CHECKED_IN = "driver_checked_in"
    ARRIVED = "arrived"
    DEPARTED = "departed"
    COMPLETED = "completed"
    MISSED = "missed"
    CANCELLED = "cancelled"


class EventType(StrEnum):
    DRIVER_CHECKED_IN = "driver_checked_in"
    ARRIVED = "arrived"
    DEPARTED = "departed"
    COMPLETED = "completed"
    GPS_VERIFIED = "gps_verified"
    ISSUE_REPORTED = "issue_reported"
    EARLY_DEPARTURE_ATTEMPT = "early_departure_attempt"
    CANCELLED = "cancelled"
    # Exceptions raised by the reliability rules (app/services/exceptions.py).
    MISSING_CHECK_IN = "missing_check_in"
    DELAY_DETECTED = "delay_detected"
    LATE_ARRIVAL = "late_arrival"
    MISSED_PICKUP = "missed_pickup"
    TRIP_NOT_COMPLETED = "trip_not_completed"


# Event types that HR sees as reliability exceptions.
EXCEPTION_EVENT_TYPES = frozenset(
    {
        EventType.EARLY_DEPARTURE_ATTEMPT,
        EventType.MISSING_CHECK_IN,
        EventType.DELAY_DETECTED,
        EventType.LATE_ARRIVAL,
        EventType.MISSED_PICKUP,
        EventType.TRIP_NOT_COMPLETED,
    }
)


class Audience(StrEnum):
    HR = "hr"
    EMPLOYEE = "employee"


class NotificationKind(StrEnum):
    # Employees
    TRIP_CONFIRMED = "trip_confirmed"
    CAB_ARRIVED = "cab_arrived"
    DELAY = "delay"
    TRIP_CANCELLED = "trip_cancelled"
    PICKUP_MISSED = "pickup_missed"
    # HR
    DRIVER_NOT_CHECKED_IN = "driver_not_checked_in"
    EARLY_DEPARTURE_ATTEMPT = "early_departure_attempt"
    MISSED_PICKUP = "missed_pickup"
    SIGNIFICANT_DELAY = "significant_delay"
    TRIP_NOT_COMPLETED = "trip_not_completed"


class Severity(StrEnum):
    WARNING = "warning"  # worth watching; may still resolve itself
    ALERT = "alert"  # needs HR attention
