import type { Direction, IncidentCategory, TripStatus } from "../api/types";

// Schedules are wall-clock times in the service timezone (backend
// SERVICE_TIMEZONE); show every timestamp in that zone too.
export const SERVICE_TIMEZONE = "Asia/Kolkata";

/** Today's date (YYYY-MM-DD) in the service timezone. */
export function serviceToday(): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: SERVICE_TIMEZONE }).format(new Date());
}

/** "08:30:00" -> "08:30". */
export function scheduleTime(value: string): string {
  return value.slice(0, 5);
}

/** An ISO timestamp as HH:MM in the service timezone. */
export function clock(value: string | null): string {
  if (!value) return "—";
  const date = new Date(/[zZ]|[+-]\d\d:\d\d$/.test(value) ? value : `${value}Z`);
  return new Intl.DateTimeFormat("en-GB", {
    timeZone: SERVICE_TIMEZONE,
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
}

export const STATUS_LABEL: Record<TripStatus, string> = {
  scheduled: "Scheduled",
  driver_checked_in: "Driver checked in",
  arrived: "Cab at pickup",
  departed: "On the way",
  completed: "Completed",
  missed: "Missed",
  cancelled: "Cancelled",
};

export const DIRECTION_LABEL: Record<Direction, string> = {
  metro_to_office: "Metro → Office",
  office_to_metro: "Office → Metro",
};

/** 0.4 -> "under a minute", 12.3 -> "12 min", 826.9 -> "13 h 47 min". */
export function minutesText(value: number): string {
  const total = Math.round(Math.abs(value));
  if (Math.abs(value) < 1) return "under a minute";
  if (total < 60) return `${total} min`;
  const hours = Math.floor(total / 60);
  const minutes = total % 60;
  return minutes ? `${hours} h ${minutes} min` : `${hours} h`;
}

/** "early_departure_attempt" -> "Early departure attempt". */
export function humanize(value: string): string {
  const text = value.replaceAll("_", " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export const CATEGORY_LABEL: Record<IncidentCategory, string> = {
  cab_did_not_arrive: "Cab did not arrive",
  cab_left_early: "Cab left early",
  cab_late: "Cab was late",
  wrong_cab: "Wrong cab",
  driver_conduct: "Driver conduct",
  other: "Other",
};
