// Shapes returned by the backend API (see backend/app/schemas).

export type TripStatus =
  | "scheduled"
  | "driver_checked_in"
  | "arrived"
  | "departed"
  | "completed"
  | "missed"
  | "cancelled";

export type Direction = "metro_to_office" | "office_to_metro";
export type Severity = "warning" | "alert";

export interface Route {
  id: number;
  name: string;
  pickup_name: string;
  pickup_latitude: number;
  pickup_longitude: number;
  destination_name: string;
  destination_latitude: number;
  destination_longitude: number;
  geofence_radius_meters: number;
  is_active: boolean;
}

export interface Schedule {
  id: number;
  route_id: number;
  cab_id: number;
  driver_id: number;
  direction: Direction;
  scheduled_departure: string; // "08:30:00", wall-clock in the service timezone
  early_departure_tolerance_minutes: number;
  late_checkin_threshold_minutes: number;
  is_active: boolean;
}

export interface Cab {
  id: number;
  registration_number: string;
  display_name: string;
  capacity: number;
}

export interface Driver {
  id: number;
  name: string;
  phone: string;
}

export interface Employee {
  id: number;
  employee_code: string;
  name: string;
  email: string;
  is_active: boolean;
}

export interface Trip {
  id: number;
  schedule_id: number;
  service_date: string;
  status: TripStatus;
  passenger_count: number;
  actual_arrival_at: string | null;
  actual_departure_at: string | null;
  completed_at: string | null;
}

export type Details = Record<string, unknown> | null;

export interface TripEvent {
  id: number;
  trip_id: number;
  event_type: string;
  occurred_at: string;
  location_verified: boolean;
  details: Details;
}

export interface TripException {
  id: number;
  trip_id: number;
  schedule_id: number;
  service_date: string;
  type: string;
  severity: Severity;
  occurred_at: string;
  details: Details;
}

export interface Notification {
  id: number;
  trip_id: number;
  audience: "hr" | "employee";
  employee_id: number | null;
  kind: string;
  message: string;
  created_at: string;
  read_at: string | null;
}

export type IncidentCategory =
  | "cab_did_not_arrive"
  | "cab_left_early"
  | "cab_late"
  | "wrong_cab"
  | "driver_conduct"
  | "other";

export interface Incident {
  id: number;
  trip_id: number;
  service_date: string;
  employee_id: number;
  employee_name: string;
  category: IncidentCategory;
  description: string | null;
  status: "open" | "resolved";
  created_at: string;
  resolved_at: string | null;
  resolution_note: string | null;
}

export interface Metrics {
  trips: number;
  operated: number;
  cancelled: number;
  completed: number;
  missed: number;
  missed_pct: number | null;
  on_time_departure_pct: number | null;
  on_time_arrival_pct: number | null;
  avg_delay_minutes: number | null;
  checkin_compliance_pct: number | null;
  early_departure_attempts: number;
  incidents: number;
  open_incidents: number;
}

export interface DayMetrics extends Metrics {
  date: string;
}

export interface GroupMetrics extends Metrics {
  id: number;
  name: string;
}

export interface Analytics {
  start: string;
  end: string;
  summary: Metrics;
  daily: DayMetrics[];
  by_route: GroupMetrics[];
  by_driver: GroupMetrics[];
}
