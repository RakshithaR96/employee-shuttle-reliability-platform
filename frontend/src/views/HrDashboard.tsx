import { Fragment, useState } from "react";

import { api } from "../api/client";
import type { Severity, TripException } from "../api/types";
import { Inbox } from "../components/Inbox";
import { TripTimeline } from "../components/TripTimeline";
import { Empty, ErrorBanner, Panel, SeverityBadge, StatusBadge } from "../components/ui";
import { type Directory, type TripRow, tripRows } from "../lib/directory";
import { DIRECTION_LABEL, clock, humanize, scheduleTime, serviceToday } from "../lib/format";
import { useResource } from "../lib/useResource";

const REFRESH_MS = 30_000;
const IN_PROGRESS = new Set(["driver_checked_in", "arrived", "departed"]);

function summarize(rows: TripRow[], exceptions: TripException[]) {
  const lateTrips = new Set(
    exceptions.filter((e) => e.type === "late_arrival").map((e) => e.trip_id),
  );
  const arrived = rows.filter((r) => r.trip.actual_arrival_at !== null);
  const onTime = arrived.filter((r) => !lateTrips.has(r.trip.id));
  return {
    total: rows.length,
    inProgress: rows.filter((r) => IN_PROGRESS.has(r.trip.status)).length,
    completed: rows.filter((r) => r.trip.status === "completed").length,
    missed: rows.filter((r) => r.trip.status === "missed").length,
    onTimePct: arrived.length ? Math.round((onTime.length / arrived.length) * 100) : null,
    alerts: exceptions.filter((e) => e.severity === "alert").length,
  };
}

function exceptionDetail(e: TripException): string {
  const d = e.details ?? {};
  for (const [key, label] of [
    ["minutes_late", "min late"],
    ["minutes_after_departure", "min after departure"],
    ["minutes_before_departure", "min early"],
    ["minutes_to_departure", "min to departure"],
    ["minutes_since_departure", "min since departure"],
  ] as const) {
    if (typeof d[key] === "number") return `${d[key]} ${label}`;
  }
  return "";
}

export function HrDashboard({ directory }: { directory: Directory }) {
  const [date, setDate] = useState(serviceToday);
  const [expanded, setExpanded] = useState<number | null>(null);
  const [severity, setSeverity] = useState<Severity | "all">("all");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const trips = useResource(() => api.trips(date), date, REFRESH_MS);
  const exceptions = useResource(() => api.exceptions(date), date, REFRESH_MS);
  const inbox = useResource(() => api.hrInbox(), "hr", REFRESH_MS);

  const rows = trips.data ? tripRows(trips.data, directory) : [];
  const allExceptions = exceptions.data ?? [];
  const stats = summarize(rows, allExceptions);
  const shownExceptions =
    severity === "all" ? allExceptions : allExceptions.filter((e) => e.severity === severity);
  const refreshKey = `${trips.data?.map((t) => t.status).join()}`;

  function reloadAll() {
    trips.reload();
    exceptions.reload();
    inbox.reload();
  }

  async function run(action: () => Promise<string>) {
    setBusy(true);
    setError(null);
    try {
      setNotice(await action());
      reloadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  const describe = (tripId: number) => {
    const row = rows.find((r) => r.trip.id === tripId);
    return row ? `${scheduleTime(row.schedule.scheduled_departure)} ${row.route.name}` : `Trip #${tripId}`;
  };

  return (
    <div className="view">
      <div className="toolbar">
        <label>
          Service date
          <input type="date" value={date} onChange={(e) => e.target.value && setDate(e.target.value)} />
        </label>
        <div className="toolbar-actions">
          <button
            className="secondary"
            disabled={busy}
            onClick={() =>
              run(async () => {
                const created = await api.generateTrips(date);
                return created.length
                  ? `Generated ${created.length} trip(s) for ${date}.`
                  : `All trips for ${date} already exist.`;
              })
            }
          >
            Generate trips
          </button>
          <button
            disabled={busy}
            onClick={() =>
              run(async () => {
                const raised = await api.evaluate(date);
                return raised.length
                  ? `Reliability checks raised ${raised.length} new exception(s).`
                  : "Reliability checks ran: nothing new.";
              })
            }
          >
            Run reliability checks
          </button>
        </div>
      </div>

      <ErrorBanner message={error ?? trips.error ?? exceptions.error} onClose={() => setError(null)} />
      {notice && (
        <div className="notice" role="status">
          {notice}
          <button className="link" onClick={() => setNotice(null)}>
            Dismiss
          </button>
        </div>
      )}

      <div className="tiles">
        <Tile label="Trips" value={stats.total} />
        <Tile label="In progress" value={stats.inProgress} />
        <Tile label="Completed" value={stats.completed} />
        <Tile label="Missed" value={stats.missed} tone={stats.missed ? "bad" : undefined} />
        <Tile
          label="On-time arrivals"
          value={stats.onTimePct === null ? "—" : `${stats.onTimePct}%`}
          tone={stats.onTimePct !== null && stats.onTimePct < 90 ? "warn" : undefined}
        />
        <Tile label="Alerts" value={stats.alerts} tone={stats.alerts ? "bad" : undefined} />
      </div>

      <div className="columns">
        <Panel title={`Trips on ${date}`}>
          {trips.loading && !trips.data ? (
            <Empty>Loading…</Empty>
          ) : rows.length === 0 ? (
            <Empty>No trips for this date. Use "Generate trips" to create them from active schedules.</Empty>
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Departs</th>
                    <th>Route</th>
                    <th>Cab · Driver</th>
                    <th>Status</th>
                    <th>Arrived</th>
                    <th>Left</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((row) => (
                    <Fragment key={row.trip.id}>
                      <tr
                        className="clickable"
                        onClick={() => setExpanded(expanded === row.trip.id ? null : row.trip.id)}
                        aria-expanded={expanded === row.trip.id}
                      >
                        <td className="mono">{scheduleTime(row.schedule.scheduled_departure)}</td>
                        <td>
                          {row.route.name}
                          <div className="muted small">{DIRECTION_LABEL[row.schedule.direction]}</div>
                        </td>
                        <td>
                          {row.cab?.display_name ?? "—"}
                          <div className="muted small">{row.driver?.name ?? "—"}</div>
                        </td>
                        <td>
                          <StatusBadge status={row.trip.status} />
                        </td>
                        <td className="mono">{clock(row.trip.actual_arrival_at)}</td>
                        <td className="mono">{clock(row.trip.actual_departure_at)}</td>
                      </tr>
                      {expanded === row.trip.id && (
                        <tr className="detail">
                          <td colSpan={6}>
                            <TripTimeline tripId={row.trip.id} refreshKey={refreshKey} />
                          </td>
                        </tr>
                      )}
                    </Fragment>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Panel>

        <div className="stack">
          <Panel
            title="Exceptions"
            actions={
              <select value={severity} onChange={(e) => setSeverity(e.target.value as Severity | "all")}>
                <option value="all">All</option>
                <option value="alert">Alerts</option>
                <option value="warning">Warnings</option>
              </select>
            }
          >
            {shownExceptions.length === 0 ? (
              <Empty>No exceptions for this date.</Empty>
            ) : (
              <ul className="feed">
                {shownExceptions.map((e) => (
                  <li key={e.id}>
                    <div className="feed-meta">
                      <SeverityBadge severity={e.severity} />
                      <span className="kind">{humanize(e.type)}</span>
                      <time>{clock(e.occurred_at)}</time>
                    </div>
                    <p>
                      {describe(e.trip_id)}
                      {exceptionDetail(e) && <span className="muted"> · {exceptionDetail(e)}</span>}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </Panel>

          <Inbox title="HR inbox" notifications={inbox.data} onChange={inbox.reload} />
        </div>
      </div>
    </div>
  );
}

function Tile({ label, value, tone }: { label: string; value: number | string; tone?: "warn" | "bad" }) {
  return (
    <div className={`tile ${tone ?? ""}`}>
      <span className="tile-value">{value}</span>
      <span className="tile-label">{label}</span>
    </div>
  );
}
