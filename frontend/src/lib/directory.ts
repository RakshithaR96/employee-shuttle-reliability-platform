import { api } from "../api/client";
import type { Cab, Direction, Driver, Route, Schedule, Trip } from "../api/types";

/** Reference data the views need to describe a trip. */
export interface Directory {
  routes: Map<number, Route>;
  schedules: Map<number, Schedule>;
  cabs: Map<number, Cab>;
  drivers: Map<number, Driver>;
}

export interface TripRow {
  trip: Trip;
  schedule: Schedule;
  route: Route;
  cab: Cab | undefined;
  driver: Driver | undefined;
}

const byId = <T extends { id: number }>(items: T[]) =>
  new Map(items.map((item) => [item.id, item]));

export async function loadDirectory(): Promise<Directory> {
  const [routes, schedules, cabs, drivers] = await Promise.all([
    api.routes(),
    api.schedules(),
    api.cabs(),
    api.drivers(),
  ]);
  return {
    routes: byId(routes),
    schedules: byId(schedules),
    cabs: byId(cabs),
    drivers: byId(drivers),
  };
}

/** Join trips with their schedule, route, cab and driver; sort by departure. */
export function tripRows(trips: Trip[], directory: Directory): TripRow[] {
  const rows: TripRow[] = [];
  for (const trip of trips) {
    const schedule = directory.schedules.get(trip.schedule_id);
    const route = schedule && directory.routes.get(schedule.route_id);
    if (!schedule || !route) continue;
    rows.push({
      trip,
      schedule,
      route,
      cab: directory.cabs.get(schedule.cab_id),
      driver: directory.drivers.get(schedule.driver_id),
    });
  }
  return rows.sort(
    (a, b) =>
      a.schedule.scheduled_departure.localeCompare(b.schedule.scheduled_departure) ||
      a.trip.id - b.trip.id,
  );
}

export interface PickupPoint {
  name: string;
  latitude: number;
  longitude: number;
}

/**
 * Where the cab picks people up. A route is a metro-office pair: metro to
 * office trips start at the route's pickup, office to metro trips at its
 * destination (mirrors backend services/geo.py pickup_point).
 */
export function pickupFor(route: Route, direction: Direction): PickupPoint {
  return direction === "office_to_metro"
    ? { name: route.destination_name, latitude: route.destination_latitude, longitude: route.destination_longitude }
    : { name: route.pickup_name, latitude: route.pickup_latitude, longitude: route.pickup_longitude };
}
