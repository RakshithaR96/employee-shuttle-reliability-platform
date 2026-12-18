import { useState } from "react";

import { api } from "../api/client";
import type { Employee } from "../api/types";
import { Inbox } from "../components/Inbox";
import { Empty, ErrorBanner, Panel, StatusBadge } from "../components/ui";
import { type Directory, pickupFor, tripRows } from "../lib/directory";
import { DIRECTION_LABEL, clock, scheduleTime, serviceToday } from "../lib/format";
import { useResource } from "../lib/useResource";

const REFRESH_MS = 20_000;

export function EmployeeView({ directory }: { directory: Directory }) {
  const employees = useResource(() => api.employees(), "employees");
  const [selected, setSelected] = useState<number | null>(null);

  const list = employees.data ?? [];
  const employee = list.find((e) => e.id === selected) ?? list[0];

  return (
    <div className="view">
      <div className="toolbar">
        <label>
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
        <p className="muted small">Demo switcher: the real app would show the signed-in employee.</p>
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
  const [error, setError] = useState<string | null>(null);
  const [toAdd, setToAdd] = useState("");

  const myRoutes = useResource(() => api.employeeRoutes(employee.id), `routes:${employee.id}`);
  const trips = useResource(() => api.trips(today), `trips:${today}`, REFRESH_MS);
  const inbox = useResource(() => api.employeeInbox(employee.id), `inbox:${employee.id}`, REFRESH_MS);

  const routeIds = new Set((myRoutes.data ?? []).map((r) => r.id));
  const rows = trips.data ? tripRows(trips.data, directory).filter((r) => routeIds.has(r.route.id)) : [];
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
              <ul className="trip-cards">
                {rows.map((row) => (
                  <li key={row.trip.id}>
                    <div className="trip-time mono">{scheduleTime(row.schedule.scheduled_departure)}</div>
                    <div className="trip-body">
                      <strong>{row.route.name}</strong>
                      <span className="muted small">
                        {DIRECTION_LABEL[row.schedule.direction]} · pickup at {pickupFor(row.route, row.schedule.direction).name}
                        {row.cab && ` · ${row.cab.display_name} (${row.cab.registration_number})`}
                      </span>
                      {row.trip.actual_arrival_at && (
                        <span className="small">Cab arrived at {clock(row.trip.actual_arrival_at)}</span>
                      )}
                    </div>
                    <StatusBadge status={row.trip.status} />
                  </li>
                ))}
              </ul>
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
                <select value={toAdd} onChange={(e) => setToAdd(e.target.value)}>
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

        <Inbox title="My notifications" notifications={inbox.data} onChange={inbox.reload} />
      </div>
    </>
  );
}
