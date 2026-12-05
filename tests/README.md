# Test Subsystem & Quality Suite (`tests/`)

## 1. Overview & Purpose
The `tests/` directory houses the offline pytest test suite, test fixtures, and SQLite audit reporting tools. It enforces strict Test-Driven Development (TDD) across all lakehouse subsystems.

---

## 2. Module Documentation Hub
To inspect this subsystem in detail, refer to its dedicated scoped specifications:

* [`tests/mission.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/mission.md) — Scope, objectives, and test harness boundaries.
* [`tests/ARCHITECTURE.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/ARCHITECTURE.md) — Fixture isolation, mocking design, and SQLite session hook flow.
* [`tests/CODEMAP.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/CODEMAP.md) — Catalog of test files, symbols, fixtures, and target module mapping.
* [`tests/DECISIONS.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/DECISIONS.md) — Architectural decisions (zero live network dependency, SQLite auditing).
* [`tests/roadmap.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/roadmap.md) — Completed test suites and active testing milestones.

---

## 3. Quick Run Commands

```bash
# Run all unit tests with automated SQLite audit
python -m pytest tests -q

# Inspect test history and failure node IDs
python -m tests.log_reporter --limit 5
```
