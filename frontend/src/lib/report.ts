import type { TripException } from "../api/types";
import type { TripRow } from "./directory";
import { DIRECTION_LABEL, STATUS_LABEL, clock, humanize, scheduleTime } from "./format";
import { minutesLate } from "./live";

type Cell = string | number | null | undefined;

function toCsv(header: string[], rows: Cell[][]): string {
  const escape = (value: Cell) => {
    const text = value === null || value === undefined ? "" : String(value);
    return /[",\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
  };
  return [header, ...rows].map((row) => row.map(escape).join(",")).join("\r\n") + "\r\n";
}

/** Build a CSV from a header and rows and download it. */
export function downloadCsv(filename: string, header: string[], rows: Cell[][]) {
  download(filename, toCsv(header, rows));
}

function download(filename: string, csv: string) {
  // Byte-order mark so Excel opens UTF-8 (e.g. the "→" in directions) correctly.
  const blob = new Blob(["\ufeff", csv], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

/** The day's trip report, one row per trip. */
export function exportTrips(date: string, rows: TripRow[], exceptions: TripException[]) {
  const byTrip = new Map<number, string[]>();
  for (const e of exceptions) byTrip.set(e.trip_id, [...(byTrip.get(e.trip_id) ?? []), humanize(e.type)]);

  download(
    `shuttle-trips-${date}.csv`,
    toCsv(
      [
        "Date",
        "Departure",
        "Route",
        "Direction",
        "Cab",
        "Registration",
        "Driver",
        "Status",
        "Arrived",
        "Departed",
        "Completed",
        "Minutes late",
        "Riders",
        "Exceptions",
      ],
      rows.map(({ trip, schedule, route, cab, driver }) => [
        trip.service_date,
        scheduleTime(schedule.scheduled_departure),
        route.name,
        DIRECTION_LABEL[schedule.direction],
        cab?.display_name,
        cab?.registration_number,
        driver?.name,
        STATUS_LABEL[trip.status],
        trip.actual_arrival_at && clock(trip.actual_arrival_at),
        trip.actual_departure_at && clock(trip.actual_departure_at),
        trip.completed_at && clock(trip.completed_at),
        minutesLate(trip, schedule.scheduled_departure),
        trip.status === "completed" ? trip.passenger_count : null,
        (byTrip.get(trip.id) ?? []).join("; "),
      ]),
    ),
  );
}

/** The day's exceptions, one row per exception. */
export function exportExceptions(date: string, rows: TripRow[], exceptions: TripException[]) {
  const byId = new Map(rows.map((r) => [r.trip.id, r]));
  download(
    `shuttle-exceptions-${date}.csv`,
    toCsv(
      ["Date", "Time", "Severity", "Exception", "Trip departure", "Route", "Driver", "Details"],
      exceptions.map((e) => {
        const row = byId.get(e.trip_id);
        return [
          e.service_date,
          clock(e.occurred_at),
          humanize(e.severity),
          humanize(e.type),
          row && scheduleTime(row.schedule.scheduled_departure),
          row?.route.name,
          row?.driver?.name,
          e.details ? JSON.stringify(e.details) : "",
        ];
      }),
    ),
  );
}
