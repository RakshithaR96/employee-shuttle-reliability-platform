import { Fragment, useState } from "react";

import { api } from "../api/client";
import type { Severity, TripException } from "../api/types";
import { ActivityLog } from "../components/ActivityLog";
import { BoardIcon, DownloadIcon, ListIcon } from "../components/icons";
import { Inbox } from "../components/Inbox";
import { IncidentList } from "../components/Incidents";
import { TripDrawer } from "../components/TripDrawer";
import { TripSlot } from "../components/TripSlot";
import { Count, Empty, ErrorBanner, SeverityBadge, StatusBadge } from "../components/ui";
import { type Directory, type TripRow, tripRows } from "../lib/directory";
import { DIRECTION_LABEL, clock, humanize, scheduleTime, serviceToday } from "../lib/format";
import { type Tone, liveState, useNow } from "../lib/live";
import { exportExceptions, exportTrips } from "../lib/report";
import { useResource } from "../lib/useResource";

const REFRESH_MS = 15_000;
const IN_PROGRESS = new Set(["driver_checked_in", "arrived", "departed"]);

type Filter = "all" | "attention" | "active" | "done";
const FILTERS: { id: Filter; label: string; tones: Tone[] | null }[] = [
  { id: "all", label: "All", tones: null },
  { id: "attention", label: "Needs attention", tones: ["warn", "bad"] },
  { id: "active", label: "Active", tones: ["info", "active"] },
  { id: "done", label: "Done", tones: ["ok", "muted"] },
];

type SideTab = "activity" | "exceptions" | "incidents" | "inbox";

function summarize(rows: TripRow[], exceptions: TripException[]) {
  const lateTrips = new Set(exceptions.filter((e) => e.type === "late_arrival").map((e) => e.trip_id));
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

/** Group trips by route, like slots in a tray. */
function trays(rows: TripRow[]) {
  const groups = new Map<number, TripRow[]>();
  for (const row of rows) groups.set(row.route.id, [...(groups.get(row.route.id) ?? []), row]);
  return [...groups.values()];
}

export function HrDashboard({ directory }: { directory: Directory }) {
  const now = useNow();
  const [date, setDate] = useState(serviceToday);
  const [layout, setLayout] = useState<"board" | "list">("board");
  const [filter, setFilter] = useState<Filter>("all");
  const [side, setSide] = useState<SideTab>("activity");
  const [severity, setSeverity] = useState<Severity | "all">("all");
  const [selected, setSelected] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const trips = useResource(() => api.trips(date), date, REFRESH_MS);
  const exceptions = useResource(() => api.exceptions(date), date, REFRESH_MS);
  const activity = useResource(() => api.activity(date), date, REFRESH_MS);
  const inbox = useResource(() => api.hrInbox(), "hr", REFRESH_MS);
  const incidents = useResource(() => api.incidents({ service_date: date }), `incidents:${date}`, REFRESH_MS);

  const rows = trips.data ? tripRows(trips.data, directory) : [];
  const allExceptions = exceptions.data ?? [];
  const stats = summarize(rows, allExceptions);
  const tones = FILTERS.find((f) => f.id === filter)?.tones;
  const shown = tones ? rows.filter((r) => tones.includes(liveState(r, now).tone)) : rows;
  const exceptionsByTrip = new Map<number, TripException[]>();
  for (const e of allExceptions) exceptionsByTrip.set(e.trip_id, [...(exceptionsByTrip.get(e.trip_id) ?? []), e]);
  const shownExceptions = severity === "all" ? allExceptions : allExceptions.filter((e) => e.severity === severity);
  const unread = inbox.data?.filter((n) => !n.read_at).length ?? 0;
  const openIncidents = incidents.data?.filter((i) => i.status === "open").length ?? 0;
  const selectedRow = rows.find((r) => r.trip.id === selected);

  function reloadAll() {
    trips.reload();
    exceptions.reload();
    activity.reload();
    inbox.reload();
    incidents.reload();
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
      <div className="page-head">
        <div>
          <h1>Operations board</h1>
          <p className="muted small">
            Reliability checks run automatically every minute · timers tick every second · data
            refreshes every {REFRESH_MS / 1000}s
          </p>
        </div>
        <div className="toolbar-actions">
          <input
            type="date"
            aria-label="Service date"
            value={date}
            onChange={(e) => e.target.value && setDate(e.target.value)}
          />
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
            Check now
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
        <Tile label="In progress" value={stats.inProgress} tone={stats.inProgress ? "active" : undefined} />
        <Tile label="Completed" value={stats.completed} tone={stats.completed ? "ok" : undefined} />
        <Tile label="Missed" value={stats.missed} tone={stats.missed ? "bad" : undefined} />
        <Tile
          label="On-time arrivals"
          value={stats.onTimePct === null ? "—" : `${stats.onTimePct}%`}
          tone={stats.onTimePct === null ? undefined : stats.onTimePct >= 90 ? "ok" : "warn"}
        />
        <Tile label="Alerts" value={stats.alerts} tone={stats.alerts ? "bad" : undefined} />
      </div>

      <div className="columns">
        <section className="panel">
          <header className="panel-header">
            <div className="segmented" role="group" aria-label="Filter trips">
              {FILTERS.map((f) => (
                <button
                  key={f.id}
                  className={filter === f.id ? "on" : undefined}
                  aria-pressed={filter === f.id}
                  onClick={() => setFilter(f.id)}
                >
                  {f.label}
                </button>
              ))}
            </div>
            <div className="panel-actions">
              <div className="segmented" role="group" aria-label="Layout">
                <button
                  className={layout === "board" ? "on" : undefined}
                  aria-pressed={layout === "board"}
                  onClick={() => setLayout("board")}
                  title="Board"
                >
                  <BoardIcon /> Board
                </button>
                <button
                  className={layout === "list" ? "on" : undefined}
                  aria-pressed={layout === "list"}
                  onClick={() => setLayout("list")}
                  title="List"
                >
                  <ListIcon /> List
                </button>
              </div>
              <button
                className="secondary"
                disabled={rows.length === 0}
                onClick={() => exportTrips(date, rows, allExceptions)}
              >
                <DownloadIcon /> Trips CSV
              </button>
            </div>
          </header>

          {trips.loading && !trips.data ? (
            <Empty>Loading…</Empty>
          ) : rows.length === 0 ? (
            <Empty>No trips for {date}. Use "Generate trips" to create them from the active schedules.</Empty>
          ) : shown.length === 0 ? (
            <Empty>No trips match this filter.</Empty>
          ) : layout === "board" ? (
            <div className="trays">
              {trays(shown).map((tray) => (
                <section key={tray[0].route.id} className="tray">
                  <header className="tray-head">
                    <h2>{tray[0].route.name}</h2>
                    <span className="muted small">{tray.length} trip(s)</span>
                  </header>
                  <div className="slots">
                    {tray.map((row) => (
                      <TripSlot
                        key={row.trip.id}
                        row={row}
                        now={now}
                        selected={row.trip.id === selected}
                        onSelect={setSelected}
                        showRoute={false}
                        exceptionCount={exceptionsByTrip.get(row.trip.id)?.length}
                      />
                    ))}
                  </div>
                </section>
              ))}
            </div>
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Departs</th>
                    <th>Route</th>
                    <th>Cab · Driver</th>
                    <th>Status</th>
                    <th>Now</th>
                    <th>Arrived</th>
                    <th>Left</th>
                  </tr>
                </thead>
                <tbody>
                  {shown.map((row) => {
                    const live = liveState(row, now);
                    return (
                      <Fragment key={row.trip.id}>
                        <tr className="clickable" onClick={() => setSelected(row.trip.id)}>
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
                          <td className={`small tone-text-${live.tone}`}>{live.text}</td>
                          <td className="mono">{clock(row.trip.actual_arrival_at)}</td>
                          <td className="mono">{clock(row.trip.actual_departure_at)}</td>
                        </tr>
                      </Fragment>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section className="panel side">
          <div className="tabs-inline" role="tablist">
            <button role="tab" aria-selected={side === "activity"} onClick={() => setSide("activity")}>
              Activity log
            </button>
            <button role="tab" aria-selected={side === "exceptions"} onClick={() => setSide("exceptions")}>
              Exceptions <Count value={allExceptions.length} tone="neutral" />
            </button>
            <button role="tab" aria-selected={side === "incidents"} onClick={() => setSide("incidents")}>
              Reports <Count value={openIncidents} />
            </button>
            <button role="tab" aria-selected={side === "inbox"} onClick={() => setSide("inbox")}>
              Inbox <Count value={unread} />
            </button>
          </div>

          {side === "activity" && (
            <ActivityLog events={activity.data} rows={rows} onSelect={setSelected} />
          )}

          {side === "exceptions" && (
            <>
              <div className="panel-actions">
                <select value={severity} onChange={(e) => setSeverity(e.target.value as Severity | "all")}>
                  <option value="all">All severities</option>
                  <option value="alert">Alerts</option>
                  <option value="warning">Warnings</option>
                </select>
                <button
                  className="secondary"
                  disabled={allExceptions.length === 0}
                  onClick={() => exportExceptions(date, rows, allExceptions)}
                >
                  <DownloadIcon /> CSV
                </button>
              </div>
              {shownExceptions.length === 0 ? (
                <Empty>No exceptions for this date.</Empty>
              ) : (
                <ul className="feed" tabIndex={0} aria-label="Exceptions">
                  {shownExceptions.map((e) => (
                    <li key={e.id}>
                      <div className="feed-meta">
                        <SeverityBadge severity={e.severity} />
                        <span className="kind">{humanize(e.type)}</span>
                        <time>{clock(e.occurred_at)}</time>
                      </div>
                      <button className="link" onClick={() => setSelected(e.trip_id)}>
                        {describe(e.trip_id)}
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </>
          )}

          {side === "incidents" && (
            <IncidentList
              incidents={incidents.data}
              rows={rows}
              canResolve
              onChange={reloadAll}
              onSelectTrip={setSelected}
            />
          )}

          {side === "inbox" && <Inbox notifications={inbox.data} onChange={inbox.reload} embedded />}
        </section>
      </div>

      {selectedRow && (
        <TripDrawer
          row={selectedRow}
          now={now}
          exceptions={exceptionsByTrip.get(selectedRow.trip.id) ?? []}
          incidents={incidents.data?.filter((i) => i.trip_id === selectedRow.trip.id) ?? []}
          onClose={() => setSelected(null)}
          onChanged={reloadAll}
        />
      )}
    </div>
  );
}

function Tile({ label, value, tone }: { label: string; value: number | string; tone?: Tone }) {
  return (
    <div className={`tile ${tone ? `tone-edge-${tone}` : ""}`}>
      <span className={`tile-value ${tone ? `tone-text-${tone}` : ""}`}>{value}</span>
      <span className="tile-label">{label}</span>
    </div>
  );
}
