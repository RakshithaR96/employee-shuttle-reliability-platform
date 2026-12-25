# Changelog

All notable changes to this project are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/).

## [1.0.0] - 2026-12-25

First complete release: a working, privacy-first shuttle reliability app with a
live demo.

### Added

- **Trip lifecycle** for drivers: check in, arrive, depart, complete and cancel,
  each recorded as a timestamped event.
- **One-time geofence check on arrival.** The location is read once, when the
  driver taps Arrived, and stored only if it falls inside the pickup point's
  radius. The pickup point follows the trip's direction (metro in the morning,
  office in the evening).
- **Early-departure protection.** Departures before the allowed window are
  blocked, and the attempt is recorded.
- **Automatic reliability rules** that run every minute in the background:
  missing check-in, running late, late arrival, missed pickup and trip not
  completed. Each rule fires at most once per trip.
- **Notifications** for riders (check-in, arrival, delays, cancellations) and
  for HR (exceptions and significant delays), written in the same transaction
  as the event that caused them.
- **Employee incident reports** with categories, resolved by HR, with the
  reporter told when it is resolved.
- **HR operations board** with live timers, route trays, a trip timeline
  drawer, an activity log, exceptions, reports and an inbox, plus CSV export.
- **Employee and driver views**, the driver view built for phones.
- **Analytics**: on-time departure and arrival rates, missed pickups, average
  delay, check-in punctuality and early-departure attempts, per day, route and
  driver, over 7 to 90 days.
- **Realistic demo history**: four weeks of trips played through the real
  services, with per-driver reliability profiles.
- Alembic migrations, GitHub Actions CI (lint, 126 backend tests, type-check
  and frontend build), MIT license.

### Fixed

- Sample history stored local times in a timezone-less column, so every trip
  appeared about 330 minutes late. All stored times are now UTC.
- Evening trips used the metro station as the pickup point. The pickup now
  depends on the trip's direction.
- Six accessibility problems found by an automated audit (dialog focus,
  unlabelled controls, unfocusable scroll areas, status colour contrast and a
  missing favicon). All views now pass with no violations.

[1.0.0]: https://github.com/RakshithaR96/employee-shuttle-reliability-platform/releases/tag/v1.0.0
