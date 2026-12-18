import { api } from "../api/client";
import type { TripEvent } from "../api/types";
import { clock, humanize } from "../lib/format";
import { useResource } from "../lib/useResource";

function describe(event: TripEvent): string | null {
  const d = event.details ?? {};
  const parts: string[] = [];
  if (typeof d.distance_meters === "number") parts.push(`${Math.round(d.distance_meters)} m from pickup`);
  if (typeof d.minutes_late === "number") parts.push(`${d.minutes_late} min late`);
  // Signed offsets from the scheduled departure (negative = after it).
  const before = d.minutes_before_departure;
  if (typeof before === "number")
    parts.push(before >= 0 ? `${before} min before departure` : `${-before} min after departure`);
  const after = d.minutes_after_schedule;
  if (typeof after === "number")
    parts.push(after >= 0 ? `${after} min after schedule` : `${-after} min before schedule`);
  if (typeof d.minutes_after_departure === "number")
    parts.push(`${d.minutes_after_departure} min after departure`);
  if (typeof d.minutes_to_departure === "number") parts.push(`${d.minutes_to_departure} min to departure`);
  if (typeof d.reason === "string") parts.push(d.reason);
  if (typeof d.category === "string") parts.push(humanize(d.category));
  if (typeof d.description === "string") parts.push(`“${d.description}”`);
  if (typeof d.note === "string") parts.push(d.note);
  if (event.location_verified) parts.push("location verified");
  return parts.length ? parts.join(" · ") : null;
}

/** The trip's audit trail, oldest first. */
export function TripTimeline({ tripId, refreshKey }: { tripId: number; refreshKey: string }) {
  const events = useResource(() => api.tripEvents(tripId), `${tripId}:${refreshKey}`);

  if (events.error) return <p className="empty">{events.error}</p>;
  if (!events.data) return <p className="empty">Loading…</p>;
  if (events.data.length === 0) return <p className="empty">No events yet.</p>;

  return (
    <ol className="timeline">
      {events.data.map((event) => (
        <li key={event.id}>
          <time>{clock(event.occurred_at)}</time>
          <strong>{humanize(event.event_type)}</strong>
          {describe(event) && <span className="muted"> — {describe(event)}</span>}
        </li>
      ))}
    </ol>
  );
}
