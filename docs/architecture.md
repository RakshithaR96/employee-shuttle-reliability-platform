# System Architecture

## Logical architecture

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

Planned next: automatic exception detection (missing check-in, late arrival,
missed pickup) and HR alerts.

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
