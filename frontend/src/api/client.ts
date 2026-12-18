import type {
  Analytics,
  Cab,
  Driver,
  Employee,
  Incident,
  IncidentCategory,
  Notification,
  Route,
  Schedule,
  Trip,
  TripEvent,
  TripException,
} from "./types";

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

function errorMessage(status: number, body: unknown): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    return detail
      .map((item: { msg?: string }) => item.msg ?? "Invalid value")
      .join("; ");
  }
  return `Request failed (${status}).`;
}

async function request<T>(method: string, path: string, body?: unknown) {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: body === undefined ? {} : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "Cannot reach the API. Is the backend running?");
  }
  const text = await response.text();
  const data: unknown = text ? JSON.parse(text) : null;
  if (!response.ok) throw new ApiError(response.status, errorMessage(response.status, data));
  return data as T;
}

const get = <T>(path: string) => request<T>("GET", path);
const post = <T>(path: string, body: unknown = {}) => request<T>("POST", path, body);

function query(params: Record<string, string | number | boolean | undefined>) {
  const entries = Object.entries(params).filter(([, v]) => v !== undefined && v !== false);
  if (entries.length === 0) return "";
  return "?" + new URLSearchParams(entries.map(([k, v]) => [k, String(v)])).toString();
}

export const api = {
  routes: () => get<Route[]>("/routes"),
  schedules: () => get<Schedule[]>("/schedules"),
  cabs: () => get<Cab[]>("/cabs"),
  drivers: () => get<Driver[]>("/drivers"),
  employees: () => get<Employee[]>("/employees"),
  employeeRoutes: (employeeId: number) => get<Route[]>(`/employees/${employeeId}/routes`),
  subscribe: (routeId: number, employeeId: number) =>
    post<Employee>(`/routes/${routeId}/subscribers`, { employee_id: employeeId }),
  unsubscribe: (routeId: number, employeeId: number) =>
    request<null>("DELETE", `/routes/${routeId}/subscribers/${employeeId}`),

  trips: (serviceDate: string) => get<Trip[]>(`/trips${query({ service_date: serviceDate })}`),
  generateTrips: (serviceDate: string) =>
    post<Trip[]>("/trips/generate", { service_date: serviceDate }),
  tripEvents: (tripId: number) => get<TripEvent[]>(`/trips/${tripId}/events`),
  activity: (serviceDate: string, limit = 200) =>
    get<TripEvent[]>(`/events${query({ service_date: serviceDate, limit })}`),
  checkIn: (tripId: number) => post<Trip>(`/trips/${tripId}/check-in`),
  arrive: (tripId: number, latitude: number, longitude: number) =>
    post<Trip>(`/trips/${tripId}/arrive`, { latitude, longitude }),
  depart: (tripId: number) => post<Trip>(`/trips/${tripId}/depart`),
  complete: (tripId: number, passengerCount?: number) =>
    post<Trip>(`/trips/${tripId}/complete`, { passenger_count: passengerCount ?? null }),
  cancel: (tripId: number, reason?: string) =>
    post<Trip>(`/trips/${tripId}/cancel`, { reason: reason || null }),

  evaluate: (serviceDate: string) =>
    post<TripException[]>("/exceptions/evaluate", { service_date: serviceDate }),
  exceptions: (serviceDate: string) =>
    get<TripException[]>(`/exceptions${query({ service_date: serviceDate })}`),

  reportIncident: (
    tripId: number,
    employeeId: number,
    category: IncidentCategory,
    description?: string,
  ) =>
    post<Incident>(`/trips/${tripId}/incidents`, {
      employee_id: employeeId,
      category,
      description: description || null,
    }),
  incidents: (filters: { service_date?: string; status?: string; employee_id?: number } = {}) =>
    get<Incident[]>(`/incidents${query(filters)}`),
  resolveIncident: (incidentId: number, note?: string) =>
    post<Incident>(`/incidents/${incidentId}/resolve`, { note: note || null }),

  analytics: (start: string, end: string) => get<Analytics>(`/analytics${query({ start, end })}`),

  hrInbox: (unread = false) => get<Notification[]>(`/notifications/hr${query({ unread })}`),
  employeeInbox: (employeeId: number, unread = false) =>
    get<Notification[]>(`/notifications/employees/${employeeId}${query({ unread })}`),
  markRead: (notificationId: number) =>
    post<Notification>(`/notifications/${notificationId}/read`),
};
