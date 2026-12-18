import { useEffect, useState } from "react";

import { api } from "../api/client";
import type { Incident, TripException } from "../api/types";
import { type TripRow, pickupFor } from "../lib/directory";
import { DIRECTION_LABEL, STATUS_LABEL, clock, humanize, scheduleTime } from "../lib/format";
import { liveState, minutesLate } from "../lib/live";
import { CloseIcon } from "./icons";
import { IncidentList } from "./Incidents";
import { TripTimeline } from "./TripTimeline";
import { ErrorBanner, SeverityBadge } from "./ui";

const CANCELLABLE = new Set(["scheduled", "driver_checked_in", "arrived"]);

interface Props {
  row: TripRow;
  now: number;
  exceptions: TripException[];
  incidents: Incident[];
  onClose: () => void;
  onChanged: () => void;
}

/** Slide-over with everything about one trip; opened by a single click on a slot. */
export function TripDrawer({ row, now, exceptions, incidents, onClose, onChanged }: Props) {
  const { trip, schedule, route, cab, driver } = row;
  const live = liveState(row, now);
  const late = minutesLate(trip, schedule.scheduled_departure);
  const [reason, setReason] = useState("");
  const [cancelling, setCancelling] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  async function cancel() {
    setError(null);
    try {
      await api.cancel(trip.id, reason.trim() || undefined);
      setCancelling(false);
      onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  const facts: [string, string][] = [
    ["Direction", DIRECTION_LABEL[schedule.direction]],
    ["Pickup", pickupFor(route, schedule.direction).name],
    ["Cab", cab ? `${cab.display_name} · ${cab.registration_number} · ${cab.capacity} seats` : "—"],
    ["Driver", driver ? `${driver.name} · ${driver.phone}` : "—"],
    ["Arrived", clock(trip.actual_arrival_at)],
    ["Departed", clock(trip.actual_departure_at)],
    ["Completed", clock(trip.completed_at)],
    ["Late by", late === null ? "—" : `${late} min`],
    ["Riders", trip.status === "completed" ? String(trip.passenger_count) : "—"],
  ];

  return (
    <>
      <div className="scrim" onClick={onClose} aria-hidden />
      <aside className="drawer" role="dialog" aria-modal="true" aria-label={`Trip at ${scheduleTime(schedule.scheduled_departure)}`}>
        <header className="drawer-head">
          <div>
            <span className="muted small">
              Trip #{trip.id} · {trip.service_date}
            </span>
            <h2>
              <span className="mono">{scheduleTime(schedule.scheduled_departure)}</span> {route.name}
            </h2>
          </div>
          <button className="icon-button" onClick={onClose} aria-label="Close">
            <CloseIcon />
          </button>
        </header>

        <div className={`live-banner tone-${live.tone}`}>
          <strong>{STATUS_LABEL[trip.status]}</strong>
          <span>{live.text}</span>
        </div>

        <dl className="facts">
          {facts.map(([label, value]) => (
            <div key={label}>
              <dt>{label}</dt>
              <dd>{value}</dd>
            </div>
          ))}
        </dl>

        {exceptions.length > 0 && (
          <section>
            <h3>Exceptions</h3>
            <ul className="plain">
              {exceptions.map((e) => (
                <li key={e.id}>
                  <SeverityBadge severity={e.severity} /> {humanize(e.type)}{" "}
                  <span className="muted small">{clock(e.occurred_at)}</span>
                </li>
              ))}
            </ul>
          </section>
        )}

        {incidents.length > 0 && (
          <section>
            <h3>Rider reports</h3>
            <IncidentList incidents={incidents} rows={[row]} canResolve onChange={onChanged} />
          </section>
        )}

        <section>
          <h3>Timeline</h3>
          <TripTimeline
            tripId={trip.id}
            refreshKey={`${trip.status}:${exceptions.length}:${incidents.map((i) => i.status).join()}`}
          />
        </section>

        <ErrorBanner message={error} onClose={() => setError(null)} />
        {CANCELLABLE.has(trip.status) && (
          <footer className="drawer-actions">
            {cancelling ? (
              <div className="inline-form">
                <input
                  autoFocus
                  placeholder="Reason (shown to riders)"
                  value={reason}
                  maxLength={300}
                  onChange={(e) => setReason(e.target.value)}
                />
                <button className="danger" onClick={cancel}>
                  Confirm cancel
                </button>
                <button className="secondary" onClick={() => setCancelling(false)}>
                  Keep trip
                </button>
              </div>
            ) : (
              <button className="danger" onClick={() => setCancelling(true)}>
                Cancel trip
              </button>
            )}
          </footer>
        )}
      </aside>
    </>
  );
}
