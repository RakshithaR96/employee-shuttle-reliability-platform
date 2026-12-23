# System Architecture

## Logical architecture

The target design. Built so far: the FastAPI trip, schedule, event,
notification (in-app), incident and analytics APIs, the background
reliability job, and one web app with HR, analytics, employee and driver
views. **Planned, not built yet:** authentication and role-based access,
the AI services, and external notification providers (email, Teams, push).
The README has a diagram of what runs today.

```text
                         +-----------------------+
                         |     HR Web Dashboard  |
                         +-----------+-----------+
                                     |
                         +-----------v-----------+
                         |       FastAPI         |
                         | Authentication / RBAC |
                         | Trip & Schedule APIs  |
                         | Event Processing      |
                         | Notifications         |
                         +-----+-----------+-----+
                               |           |
                 +-------------+           +----------------+
                 |                                        |
        +--------v---------+                      +---------v--------+
        |    PostgreSQL    |                      |    AI Services   |
        | Users            |                      | HR Assistant     |
        | Trips            |                      | Anomaly Detection|
        | Schedules        |                      | Delay Prediction |
        | Events           |                      +------------------+
        +------------------+
                 ^
                 |
        +--------+---------+
        |                  |
+-------+--------+  +------+---------+
| Driver App     |  | Employee Web  |
| Assigned trips |  | Schedule      |
| Arrived        |  | Trip status   |
| Depart         |  | Notifications |
| Complete       |  | Issue report  |
+----------------+  +----------------+

External services:
- Maps/geocoding/geofence provider for event-time verification
- Email/Teams/push notification provider
```

## Trip state machine

Implemented in `backend/app/services/trips.py`. Every transition records a
`TripEvent`.

```text
SCHEDULED ──check-in──▶ DRIVER_CHECKED_IN ──arrive──▶ ARRIVED ──depart──▶ DEPARTED ──complete──▶ COMPLETED
    │                                                    ▲
    └──────────────────────arrive────────────────────────┘

SCHEDULED / DRIVER_CHECKED_IN / ARRIVED ──cancel──▶ CANCELLED
```

| Action | Rule | On failure |
| --- | --- | --- |
| `POST /api/trips/{id}/check-in` | Trip must be `scheduled` | 409 |
| `POST /api/trips/{id}/arrive` | One location reading must be within the route's geofence radius of the pickup point (route pickup for `metro_to_office`, route destination for `office_to_metro`) | 422; nothing is stored |
| `POST /api/trips/{id}/depart` | Not before scheduled departure minus `early_departure_tolerance_minutes` | 409, and an `early_departure_attempt` event is recorded for HR |
| `POST /api/trips/{id}/complete` | Trip must be `departed`; optional `passenger_count` ≤ cab capacity | 409 / 422 |
| `POST /api/trips/{id}/cancel` | Trip not yet departed; optional reason | 409 |

Schedule times are wall-clock times in `SERVICE_TIMEZONE` (default
`Asia/Kolkata`). Trips are created one at a time (`POST /api/trips`) or for
every active schedule on a date (`POST /api/trips/generate`, safe to repeat);
there is at most one trip per schedule per day.

## Exception detection

Implemented in `backend/app/services/exceptions.py`. `POST
/api/exceptions/evaluate` sweeps one service date (default: today in
`SERVICE_TIMEZONE`) and returns only newly raised exceptions. Each rule fires
at most once per trip and is stored as a `TripEvent`, so exceptions are part
of the trip's audit trail.

The app also runs the rules by itself: on startup it starts a background
task (`services/scheduler.py`) that sweeps yesterday and today every
`RELIABILITY_CHECK_INTERVAL_SECONDS` (default 60; 0 turns it off).
Yesterday is included so late-evening trips still get a "trip not
completed" alert after midnight. A failed sweep is logged and retried at
the next interval.

With D = scheduled departure:

| Exception | Fires when | Severity | Effect |
| --- | --- | --- | --- |
| `missing_check_in` | Trip still `scheduled` at D − `late_checkin_threshold_minutes` (per schedule, default 5) | warning | — |
| `delay_detected` | Not arrived by D + `LATE_ARRIVAL_GRACE_MINUTES` (default 2) | warning | — |
| `late_arrival` | Arrival later than D + `LATE_ARRIVAL_GRACE_MINUTES` (default 2) | warning | — |
| `missed_pickup` | Not arrived by D + `MISSED_PICKUP_AFTER_MINUTES` (default 15) | alert | Trip becomes `missed` |
| `trip_not_completed` | `departed` for `TRIP_COMPLETION_TIMEOUT_MINUTES` (default 120) | alert | — |
| `early_departure_attempt` | Recorded by the lifecycle when departure is blocked | alert | — |

A missed pickup suppresses the missing check-in and delay warnings if they
would fire in the same sweep. Cancelled trips are skipped.

`GET /api/exceptions` is the HR feed, newest first, filterable by
`service_date`, `severity` and `type`.

## Notifications

Implemented in `backend/app/services/notifications.py`. Every call to
`record_event` also creates that event's notifications in the same
transaction, so each notification belongs to exactly one event and is never
sent twice. They are in-app only for now (no email/SMS/push).

Employees receive notifications for the routes they subscribe to
(`/api/routes/{id}/subscribers`); HR has one shared inbox.

| Event | Employees (route subscribers) | HR |
| --- | --- | --- |
| `driver_checked_in` | `trip_confirmed` | — |
| `arrived` | `cab_arrived` | — |
| `delay_detected` | `delay` | — |
| `cancelled` | `trip_cancelled` (with the reason, if given) | — |
| `missed_pickup` | `pickup_missed` | `missed_pickup` |
| `missing_check_in` | — | `driver_not_checked_in` |
| `early_departure_attempt` | — | `early_departure_attempt` |
| `late_arrival` | — | `significant_delay`, only when at least `SIGNIFICANT_DELAY_MINUTES` (default 10) late |
| `trip_not_completed` | — | `trip_not_completed` |
| `issue_reported` | — | `incident_reported` |
| `incident_resolved` | `incident_resolved`, only to the employee who reported it | — |

API: `GET /api/notifications/hr`, `GET /api/notifications/employees/{id}`
(both newest first, `?unread=true` to filter) and
`POST /api/notifications/{id}/read`.

Planned next: email/push delivery and delivery-success tracking.

## Incident reports

Implemented in `backend/app/services/incidents.py`. A rider of a trip's
route (an employee subscribed to it) reports a problem with
`POST /api/trips/{id}/incidents`: a category (`cab_did_not_arrive`,
`cab_left_early`, `cab_late`, `wrong_cab`, `driver_conduct`, `other`) and an
optional description of up to 500 characters. Each employee can report each
category once per trip; others get 403, repeats 409.

Reporting records an `issue_reported` trip event, so the report shows in the
trip's timeline, in the HR exceptions feed (as a warning) and, through
notifications, in the HR inbox. `POST /api/incidents/{id}/resolve` closes it
with an optional note and records `incident_resolved`, which notifies only
the employee who reported it. `GET /api/incidents` lists reports, newest
first, filterable by `service_date`, `status`, `employee_id` and `trip_id`.

## Key design decision: event-based GPS

The system does not stream driver coordinates continuously.

A location check happens only when the driver performs an event that requires physical verification, such as `Arrived at pickup`.

The backend validates the distance to the configured geofence and records a verification event. This gives HR an auditable event trail without continuous surveillance.

## Main components

### FastAPI backend
Owns authentication, authorization, schedules, trips, event validation, notifications, and reporting APIs.

### PostgreSQL
System of record for users, schedules, trips, event history, configurations, incidents, and analytics aggregates.

### Driver client
A mobile-friendly web/PWA can be used initially to avoid native-app overhead. Native Android can be introduced later if required for reliable background/device integration.

### Employee client
Responsive web application/PWA for schedules, trip status, notifications, and issue reporting.

### HR dashboard
Operational monitoring, exceptions, historical metrics, reports, and AI-assisted insights.

### AI service
Separated from the transactional API so AI failures cannot block core shuttle operations.

## Security principles
- RBAC: HR, Driver, Employee
- Short-lived authentication tokens/session controls
- Server-side authorization on every protected resource
- Secrets stored outside source code
- Audit trail for administrative changes
- Minimal location retention
- No AI access to data outside the user's authorization scope

## Analytics

Implemented in `backend/app/services/analytics.py`. `GET
/api/analytics?start=&end=` (at most 366 days) returns the success metrics
from the requirements overall, for every date in the range, per route and
per driver. With D = scheduled departure:

| Metric | Definition |
| --- | --- |
| Operated trips | Trips in the range that were not cancelled; every rate is over these |
| On-time departure % | Departed no later than D + `LATE_ARRIVAL_GRACE_MINUTES` |
| On-time arrival % | Arrived at the pickup no later than D + grace |
| Average delay | Mean of max(0, arrival − D) over trips that arrived |
| Missed % | Trips the reliability rules marked missed |
| Check-in compliance % | Driver checked in by D − the schedule's check-in threshold |
| Early departure attempts | Departures blocked by the lifecycle |
| Rider reports | Incidents on those trips, and how many are open |

The web app's Analytics view compares the headline metrics with targets
(on-time ≥ 90 %, missed ≤ 2 %, average delay ≤ 2 min, check-in ≥ 90 %).
