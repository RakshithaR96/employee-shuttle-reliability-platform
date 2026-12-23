import { useState } from "react";

import { api } from "../api/client";
import type { Employee } from "../api/types";
import { Inbox } from "../components/Inbox";
import { IncidentList, ReportDialog } from "../components/Incidents";
import { TripSlot } from "../components/TripSlot";
import { Empty, ErrorBanner, Panel } from "../components/ui";
import { type Directory, pickupFor, tripRows } from "../lib/directory";
import { DIRECTION_LABEL, serviceToday } from "../lib/format";
import { useNow } from "../lib/live";
import { useResource } from "../lib/useResource";

const REFRESH_MS = 20_000;

export function EmployeeView({ directory }: { directory: Directory }) {
  const employees = useResource(() => api.employees(), "employees");
  const [selected, setSelected] = useState<number | null>(null);

  const list = employees.data ?? [];
  const employee = list.find((e) => e.id === selected) ?? list[0];

  return (
    <div className="view">
      <div className="page-head">
        <div>
          <h1>My shuttles</h1>
          <p className="muted small">Demo switcher: the real app would show the signed-in employee.</p>
        </div>
        <label className="field">
          Viewing as
          <select
            value={employee?.id ?? ""}
            onChange={(e) => setSelected(Number(e.target.value))}
            disabled={list.length === 0}
          >
            {list.map((e) => (
              <option key={e.id} value={e.id}>
                {e.name} ({e.employee_code})
              </option>
            ))}
          </select>
        </label>
      </div>
      <ErrorBanner message={employees.error} />
      {employees.data && list.length === 0 && (
        <Empty>No employees yet. Run the demo seed script or add employees through the API.</Empty>
      )}
      {employee && <EmployeeHome key={employee.id} employee={employee} directory={directory} />}
    </div>
  );
}

function EmployeeHome({ employee, directory }: { employee: Employee; directory: Directory }) {
  const today = serviceToday();
  const now = useNow();
  const [error, setError] = useState<string | null>(null);
  const [toAdd, setToAdd] = useState("");
  const [reporting, setReporting] = useState<number | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const myRoutes = useResource(() => api.employeeRoutes(employee.id), `routes:${employee.id}`);
  const trips = useResource(() => api.trips(today), `trips:${today}`, REFRESH_MS);
  const inbox = useResource(() => api.employeeInbox(employee.id), `inbox:${employee.id}`, REFRESH_MS);
  const reports = useResource(
    () => api.incidents({ employee_id: employee.id }),
    `reports:${employee.id}`,
    REFRESH_MS,
  );

  const routeIds = new Set((myRoutes.data ?? []).map((r) => r.id));
  const rows = trips.data ? tripRows(trips.data, directory).filter((r) => routeIds.has(r.route.id)) : [];
  const reportingRow = rows.find((r) => r.trip.id === reporting);
  const otherRoutes = [...directory.routes.values()].filter((r) => r.is_active && !routeIds.has(r.id));

  async function change(action: () => Promise<unknown>) {
    setError(null);
    try {
      await action();
      myRoutes.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  return (
    <>
      <ErrorBanner message={error ?? trips.error ?? myRoutes.error} onClose={() => setError(null)} />
      {notice && (
        <div className="notice" role="status">
          {notice}
          <button className="link" onClick={() => setNotice(null)}>
            Dismiss
          </button>
        </div>
      )}
      <div className="columns">
        <div className="stack">
          <Panel title="Today's shuttles">
            {rows.length === 0 ? (
              <Empty>
                {routeIds.size === 0
                  ? "Subscribe to a route to see its shuttles."
                  : "No shuttles on your routes today."}
              </Empty>
            ) : (
              <div className="slots">
                {rows.map((row) => (
                  <TripSlot
                    key={row.trip.id}
                    row={row}
                    now={now}
                    subtitle={`${DIRECTION_LABEL[row.schedule.direction]} · from ${pickupFor(row.route, row.schedule.direction).name}`}
                    footer={
                      <button className="link" onClick={() => setReporting(row.trip.id)}>
                        Report a problem
                      </button>
                    }
                  />
                ))}
              </div>
            )}
          </Panel>

          <Panel title="My routes">
            {myRoutes.data && myRoutes.data.length === 0 && <Empty>Not subscribed to any route.</Empty>}
            <ul className="chips">
              {(myRoutes.data ?? []).map((route) => (
                <li key={route.id}>
                  {route.name}
                  <button
                    className="link"
                    aria-label={`Unsubscribe from ${route.name}`}
                    onClick={() => change(() => api.unsubscribe(route.id, employee.id))}
                  >
                    ✕
                  </button>
                </li>
              ))}
            </ul>
            {otherRoutes.length > 0 && (
              <div className="inline-form">
                <select aria-label="Route to subscribe to" value={toAdd} onChange={(e) => setToAdd(e.target.value)}>
                  <option value="">Add a route…</option>
                  {otherRoutes.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.name}
                    </option>
                  ))}
                </select>
                <button
                  className="secondary"
                  disabled={!toAdd}
                  onClick={() =>
                    change(async () => {
                      await api.subscribe(Number(toAdd), employee.id);
                      setToAdd("");
                    })
                  }
                >
                  Subscribe
                </button>
              </div>
            )}
          </Panel>
        </div>

        <div className="stack">
          <Inbox title="My notifications" notifications={inbox.data} onChange={inbox.reload} />
          <Panel title="My reports">
            <IncidentList incidents={reports.data} rows={rows} showReporter={false} />
          </Panel>
        </div>
      </div>
      {reportingRow && (
        <ReportDialog
          row={reportingRow}
          employeeId={employee.id}
          onClose={() => setReporting(null)}
          onReported={() => {
            setReporting(null);
            setNotice("Thanks: your report was sent to HR.");
            reports.reload();
          }}
        />
      )}
    </>
  );
}
