import { useRef, useState } from "react";

import { api } from "../api/client";
import type { Incident, IncidentCategory } from "../api/types";
import type { TripRow } from "../lib/directory";
import { CATEGORY_LABEL, clock, scheduleTime } from "../lib/format";
import { useDialog } from "../lib/useDialog";
import { CloseIcon } from "./icons";
import { Empty, ErrorBanner } from "./ui";

function tripLabel(incident: Incident, rows: TripRow[]): string {
  const row = rows.find((r) => r.trip.id === incident.trip_id);
  return row
    ? `${scheduleTime(row.schedule.scheduled_departure)} ${row.route.name}`
    : `Shuttle on ${new Date(`${incident.service_date}T00:00:00`).toLocaleDateString("en-GB", { day: "numeric", month: "short" })}`;
}

/** Incident reports; HR can resolve open ones with a note. */
export function IncidentList({
  incidents,
  rows,
  canResolve = false,
  showReporter = true,
  onChange,
  onSelectTrip,
}: {
  incidents: Incident[] | null;
  rows: TripRow[];
  canResolve?: boolean;
  showReporter?: boolean;
  onChange?: () => void;
  onSelectTrip?: (tripId: number) => void;
}) {
  const [resolving, setResolving] = useState<number | null>(null);
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function resolve(id: number) {
    setError(null);
    try {
      await api.resolveIncident(id, note.trim() || undefined);
      setResolving(null);
      setNote("");
      onChange?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  if (incidents === null) return <Empty>Loading…</Empty>;
  if (incidents.length === 0) return <Empty>No reports.</Empty>;

  return (
    <>
      <ErrorBanner message={error} onClose={() => setError(null)} />
      <ul className="feed" tabIndex={0} aria-label="Rider reports">
        {incidents.map((i) => (
          <li key={i.id} className={i.status === "open" ? "unread" : "read"}>
            <div className="feed-meta">
              <span className={`badge incident-${i.status}`}>{i.status === "open" ? "Open" : "Resolved"}</span>
              <span className="kind">{CATEGORY_LABEL[i.category]}</span>
              <time>{clock(i.created_at)}</time>
            </div>
            {onSelectTrip ? (
              <button className="link" onClick={() => onSelectTrip(i.trip_id)}>
                {tripLabel(i, rows)}
              </button>
            ) : (
              <span className="small">{tripLabel(i, rows)}</span>
            )}
            {showReporter && <span className="muted small">Reported by {i.employee_name}</span>}
            {i.description && <p className="quote">“{i.description}”</p>}
            {i.status === "resolved" && (
              <p className="small tone-text-ok">
                Resolved {clock(i.resolved_at)}
                {i.resolution_note && `: ${i.resolution_note}`}
              </p>
            )}
            {canResolve && i.status === "open" &&
              (resolving === i.id ? (
                <div className="inline-form">
                  <input
                    autoFocus
                    placeholder="Note to the employee (optional)"
                    maxLength={500}
                    value={note}
                    onChange={(e) => setNote(e.target.value)}
                  />
                  <button onClick={() => resolve(i.id)}>Resolve</button>
                  <button className="secondary" onClick={() => setResolving(null)}>
                    Back
                  </button>
                </div>
              ) : (
                <button className="link" onClick={() => setResolving(i.id)}>
                  Resolve…
                </button>
              ))}
          </li>
        ))}
      </ul>
    </>
  );
}

const CATEGORIES = Object.keys(CATEGORY_LABEL) as IncidentCategory[];

/** Dialog for an employee to report a problem with one trip. */
export function ReportDialog({
  row,
  employeeId,
  onClose,
  onReported,
}: {
  row: TripRow;
  employeeId: number;
  onClose: () => void;
  onReported: () => void;
}) {
  const [category, setCategory] = useState<IncidentCategory>("cab_did_not_arrive");
  const [description, setDescription] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const ref = useRef<HTMLFormElement>(null);
  useDialog(ref, onClose);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api.reportIncident(row.trip.id, employeeId, category, description.trim() || undefined);
      onReported();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <div className="scrim" onClick={onClose} aria-hidden />
      <form ref={ref} tabIndex={-1} className="drawer" role="dialog" aria-modal="true" aria-label="Report a problem" onSubmit={submit}>
        <header className="drawer-head">
          <div>
            <span className="muted small">Report a problem</span>
            <h2>
              <span className="mono">{scheduleTime(row.schedule.scheduled_departure)}</span> {row.route.name}
            </h2>
          </div>
          <button type="button" className="icon-button" onClick={onClose} aria-label="Close">
            <CloseIcon />
          </button>
        </header>

        <fieldset className="choices">
          <legend>What went wrong?</legend>
          {CATEGORIES.map((c) => (
            <label key={c} className={category === c ? "on" : undefined}>
              <input
                type="radio"
                name="category"
                value={c}
                checked={category === c}
                onChange={() => setCategory(c)}
              />
              {CATEGORY_LABEL[c]}
            </label>
          ))}
        </fieldset>

        <label className="field">
          Details (optional)
          <textarea
            rows={4}
            maxLength={500}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="e.g. Waited at the pickup until 08:50"
          />
          <span className="muted small">{description.length}/500 · HR will see your name with this report.</span>
        </label>

        <ErrorBanner message={error} onClose={() => setError(null)} />
        <footer className="drawer-actions">
          <div className="actions">
            <button type="submit" disabled={busy}>
              Send report
            </button>
            <button type="button" className="secondary" onClick={onClose}>
              Cancel
            </button>
          </div>
        </footer>
      </form>
    </>
  );
}
