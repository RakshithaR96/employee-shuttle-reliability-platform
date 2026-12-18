# Data Model

## Core entities

- **Employee** — employee identity and active status.
- **Driver** — driver/vendor identity and active status.
- **Cab** — vehicle identity, capacity, and active status.
- **Route** — pickup/destination coordinates and geofence configuration.
- **Schedule** — operational plan connecting route, cab, driver, direction, and timing rules.
- **Trip** — one concrete execution of a schedule on a service date (a plain `DATE`; unique per schedule per day).
- **TripEvent** — append-only audit trail: check-in, arrival, departure, completion, cancellation, early-departure attempts, reliability exceptions (missing check-in, delay, late arrival, missed pickup, trip not completed), and issue reporting. Extra facts (distance from pickup, minutes early/late, cancel reason) live in `metadata_json`, exposed as `details` in the API.
- **RouteSubscription** — an employee who rides a route (unique per employee per route); decides who receives that route's trip notifications.
- **Incident** — a problem an employee reported about a trip on a route they ride: category, optional description, `open`/`resolved` status, resolution note. Unique per trip, employee and category. Reporting and resolving are also recorded as `TripEvent`s.
- **Notification** — an in-app message created from one `TripEvent`, either for one employee (`audience = employee`) or for the shared HR inbox (`audience = hr`, no employee). `read_at` records when it was first read.

## Privacy decision

There is deliberately no driver-location stream. A `TripEvent` contains coordinates only for a verified arrival: the single reading sent when the driver taps Arrived, stored only if it is inside the geofence. Rejected readings are not stored.

This allows the platform to verify events such as “cab arrived at the metro pickup point” without retaining a continuous trail of the driver's movements.

## AI readiness

Structured trip and event history can later support:

- delay prediction
- anomaly detection
- route reliability scoring
- recurring issue detection
- operational recommendations

The AI layer will consume historical operational events rather than requiring continuous surveillance.
