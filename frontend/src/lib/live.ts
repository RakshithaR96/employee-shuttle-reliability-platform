import { useEffect, useState } from "react";

import type { Trip, TripStatus } from "../api/types";
import { clock } from "./format";
import type { TripRow } from "./directory";

// Asia/Kolkata has no daylight saving, so a fixed offset turns a schedule's
// wall-clock time into an exact instant. Keep in step with SERVICE_TIMEZONE.
const SERVICE_UTC_OFFSET = "+05:30";

/** Current time, re-rendering every `intervalMs` (default 1 s). */
export function useNow(intervalMs = 1000): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), intervalMs);
    return () => window.clearInterval(timer);
  }, [intervalMs]);
  return now;
}

export function departureAt(serviceDate: string, scheduledDeparture: string): number {
  return Date.parse(`${serviceDate}T${scheduledDeparture.slice(0, 8)}${SERVICE_UTC_OFFSET}`);
}

function instant(value: string | null): number | null {
  if (!value) return null;
  return Date.parse(/[zZ]|[+-]\d\d:\d\d$/.test(value) ? value : `${value}Z`);
}

/** "45s", "12m", "1h 05m". Never negative, so a timer never runs backwards. */
export function duration(ms: number): string {
  const total = Math.max(0, Math.floor(ms / 1000));
  if (total < 60) return `${total}s`;
  const minutes = Math.floor(total / 60);
  if (minutes < 60) return `${minutes}m`;
  return `${Math.floor(minutes / 60)}h ${String(minutes % 60).padStart(2, "0")}m`;
}

export type Tone = "idle" | "info" | "active" | "ok" | "warn" | "bad" | "muted";

export interface LiveState {
  /** Short phrase for the slot, e.g. "Departs in 12m". */
  text: string;
  tone: Tone;
  /** 0..1 progress towards departure, for the slot's countdown bar. */
  progress: number | null;
}

const COUNTDOWN_WINDOW_MS = 60 * 60 * 1000; // bar starts filling an hour out

/** What a trip slot says right now; recomputed every second. */
export function liveState(row: TripRow, now: number): LiveState {
  const { trip, schedule } = row;
  const departs = departureAt(trip.service_date, schedule.scheduled_departure);
  const checkInDue = departs - schedule.late_checkin_threshold_minutes * 60_000;
  const untilDeparture = departs - now;
  const progress = Math.min(1, Math.max(0, 1 - untilDeparture / COUNTDOWN_WINDOW_MS));
  const arrived = instant(trip.actual_arrival_at);
  const departed = instant(trip.actual_departure_at);
  const status: TripStatus = trip.status;

  switch (status) {
    case "scheduled":
      if (now >= departs) return { text: `Overdue ${duration(now - departs)}`, tone: "bad", progress: 1 };
      if (now >= checkInDue)
        return { text: `No check-in · departs in ${duration(untilDeparture)}`, tone: "warn", progress };
      return { text: `Departs in ${duration(untilDeparture)}`, tone: "idle", progress };
    case "driver_checked_in":
      if (now >= departs) return { text: `Not at pickup · ${duration(now - departs)} late`, tone: "warn", progress: 1 };
      return { text: `Driver ready · departs in ${duration(untilDeparture)}`, tone: "info", progress };
    case "arrived":
      return {
        text:
          now < departs
            ? `At pickup ${duration(now - (arrived ?? now))} · leaves in ${duration(untilDeparture)}`
            : `At pickup ${duration(now - (arrived ?? now))} · ready to leave`,
        tone: "active",
        progress,
      };
    case "departed":
      return { text: `On the way ${duration(now - (departed ?? now))}`, tone: "active", progress: null };
    case "completed":
      return {
        text: `Done ${clock(trip.completed_at)}${trip.passenger_count ? ` · ${trip.passenger_count} riders` : ""}`,
        tone: "ok",
        progress: null,
      };
    case "missed":
      return { text: "Pickup missed", tone: "bad", progress: null };
    case "cancelled":
      return { text: "Cancelled", tone: "muted", progress: null };
  }
}

/** Minutes the cab arrived after departure time (null if on time / not arrived). */
export function minutesLate(trip: Trip, scheduledDeparture: string): number | null {
  const arrived = instant(trip.actual_arrival_at);
  if (arrived === null) return null;
  const late = (arrived - departureAt(trip.service_date, scheduledDeparture)) / 60_000;
  return late > 0 ? Math.round(late * 10) / 10 : null;
}
