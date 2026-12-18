import { useState } from "react";

import { api } from "../api/client";
import type { Driver, Trip } from "../api/types";
import { TripTimeline } from "../components/TripTimeline";
import { Empty, ErrorBanner, Panel, StatusBadge } from "../components/ui";
import { type Directory, type PickupPoint, type TripRow, pickupFor, tripRows } from "../lib/directory";
import { DIRECTION_LABEL, scheduleTime, serviceToday } from "../lib/format";
import { liveState, useNow } from "../lib/live";
import { useResource } from "../lib/useResource";

/**
 * One location reading, taken only when the driver taps "Arrived".
 * There is no tracking: nothing is read before or after that tap.
 */
function readLocation(pickup: PickupPoint, simulate: boolean): Promise<[number, number]> {
  if (simulate) return Promise.resolve([pickup.latitude, pickup.longitude]);
  return new Promise((resolve, reject) => {
    if (!navigator.geolocation) {
      reject(new Error("This browser cannot share a location."));
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (position) => resolve([position.coords.latitude, position.coords.longitude]),
      () => reject(new Error("Location permission is needed to confirm arrival.")),
      { enableHighAccuracy: true, timeout: 10_000, maximumAge: 0 },
    );
  });
}

export function DriverView({ directory }: { directory: Directory }) {
  const drivers = [...directory.drivers.values()];
  const [selected, setSelected] = useState<number | null>(null);
  const driver = drivers.find((d) => d.id === selected) ?? drivers[0];

  return (
    <div className="view">
      <div className="page-head">
        <div>
          <h1>Today's trips</h1>
          <p className="muted small">
            Location is read once, only when you tap Arrived, to check you are at the pickup point.
          </p>
        </div>
        <label className="field">
          Driver
          <select
            value={driver?.id ?? ""}
            onChange={(e) => setSelected(Number(e.target.value))}
            disabled={drivers.length === 0}
          >
            {drivers.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name}
              </option>
            ))}
          </select>
        </label>
      </div>
      {drivers.length === 0 ? (
        <Empty>No drivers yet. Run the demo seed script or add drivers through the API.</Empty>
      ) : (
        driver && <DriverTrips key={driver.id} driver={driver} directory={directory} />
      )}
    </div>
  );
}

function DriverTrips({ driver, directory }: { driver: Driver; directory: Directory }) {
  const today = serviceToday();
  const trips = useResource(() => api.trips(today), `trips:${today}`, 30_000);
  const [simulate, setSimulate] = useState(true);
  const now = useNow();
  const [error, setError] = useState<string | null>(null);

  const rows = trips.data
    ? tripRows(trips.data, directory).filter((r) => r.schedule.driver_id === driver.id)
    : [];

  async function act(action: () => Promise<Trip>) {
    setError(null);
    try {
      await action();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      trips.reload();
    }
  }

  return (
    <>
      <label className="toggle">
        <input type="checkbox" checked={simulate} onChange={(e) => setSimulate(e.target.checked)} />
        Demo: report the pickup point's coordinates instead of this device's location
      </label>
      <ErrorBanner message={error ?? trips.error} onClose={() => setError(null)} />
      {trips.data && rows.length === 0 && <Empty>No trips for {driver.name} today.</Empty>}
      <div className="driver-grid">
        {rows.map((row) => (
          <DriverTripCard key={row.trip.id} row={row} now={now} simulate={simulate} act={act} />
        ))}
      </div>
    </>
  );
}

function DriverTripCard({
  row,
  now,
  simulate,
  act,
}: {
  row: TripRow;
  now: number;
  simulate: boolean;
  act: (action: () => Promise<Trip>) => Promise<void>;
}) {
  const { trip, route, schedule, cab } = row;
  const pickup = pickupFor(route, schedule.direction);
  const [passengers, setPassengers] = useState("");
  const id = trip.id;
  const s = trip.status;
  const live = liveState(row, now);
  // The one button the driver needs next is the primary one.
  const next =
    s === "scheduled" ? "check-in" : s === "driver_checked_in" ? "arrive" : s === "arrived" ? "depart" : s === "departed" ? "complete" : null;
  const style = (step: string) => (step === next ? undefined : "secondary");

  return (
    <Panel
      title={
        <>
          <span className="mono">{scheduleTime(schedule.scheduled_departure)}</span> {route.name}
        </>
      }
      actions={<StatusBadge status={s} />}
    >
      <div className={`live-banner tone-${live.tone}`}>{live.text}</div>
      <p className="muted small">
        {DIRECTION_LABEL[schedule.direction]} · pickup at {pickup.name}
        {cab && ` · ${cab.display_name}, ${cab.capacity} seats`}
      </p>
      <div className="actions">
        <button className={style("check-in")} disabled={s !== "scheduled"} onClick={() => act(() => api.checkIn(id))}>
          Check in
        </button>
        <button
          className={style("arrive")}
          disabled={s !== "scheduled" && s !== "driver_checked_in"}
          onClick={() =>
            act(async () => {
              const [lat, lon] = await readLocation(pickup, simulate);
              return api.arrive(id, lat, lon);
            })
          }
        >
          Arrived at pickup
        </button>
        <button className={style("depart")} disabled={s !== "arrived"} onClick={() => act(() => api.depart(id))}>
          Depart
        </button>
        <span className="inline-form">
          <input
            type="number"
            min={0}
            max={cab?.capacity}
            placeholder="Riders"
            value={passengers}
            onChange={(e) => setPassengers(e.target.value)}
            disabled={s !== "departed"}
            aria-label="Passenger count"
          />
          <button
            className={style("complete")}
            disabled={s !== "departed"}
            onClick={() => act(() => api.complete(id, passengers === "" ? undefined : Number(passengers)))}
          >
            Complete
          </button>
        </span>
        <button
          className="danger"
          disabled={s === "completed" || s === "cancelled" || s === "missed" || s === "departed"}
          onClick={() => {
            const reason = window.prompt("Reason for cancelling this trip?");
            if (reason !== null) void act(() => api.cancel(id, reason));
          }}
        >
          Cancel
        </button>
      </div>
      <TripTimeline tripId={id} refreshKey={s} />
    </Panel>
  );
}
