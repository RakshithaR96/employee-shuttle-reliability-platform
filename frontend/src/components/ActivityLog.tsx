import type { TripEvent } from "../api/types";
import type { TripRow } from "../lib/directory";
import { clock, humanize, scheduleTime } from "../lib/format";
import { Empty } from "./ui";

const TONE: Record<string, string> = {
  driver_checked_in: "info",
  arrived: "active",
  departed: "active",
  completed: "ok",
  cancelled: "muted",
  missing_check_in: "warn",
  delay_detected: "warn",
  late_arrival: "warn",
  missed_pickup: "bad",
  early_departure_attempt: "bad",
  trip_not_completed: "bad",
  issue_reported: "warn",
  incident_resolved: "ok",
};

/** Live feed of every trip event of the day, newest first. */
export function ActivityLog({
  events,
  rows,
  onSelect,
}: {
  events: TripEvent[] | null;
  rows: TripRow[];
  onSelect: (tripId: number) => void;
}) {
  if (events === null) return <Empty>Loading…</Empty>;
  if (events.length === 0) return <Empty>No activity yet for this date.</Empty>;
  const byTrip = new Map(rows.map((r) => [r.trip.id, r]));

  return (
    <ol className="activity" tabIndex={0} aria-label="Activity log">
      {events.map((event) => {
        const row = byTrip.get(event.trip_id);
        return (
          <li key={event.id}>
            <time className="mono">{clock(event.occurred_at)}</time>
            <span className={`dot tone-${TONE[event.event_type] ?? "idle"}`} aria-hidden />
            <button className="activity-body" onClick={() => onSelect(event.trip_id)}>
              <strong>{humanize(event.event_type)}</strong>
              <span className="muted">
                {row
                  ? `${scheduleTime(row.schedule.scheduled_departure)} ${row.route.name}`
                  : `Trip #${event.trip_id}`}
              </span>
            </button>
          </li>
        );
      })}
    </ol>
  );
}
