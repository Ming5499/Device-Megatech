# M3-Backend: Dashboard/Calendar/Log/Self-Service — Design

**Status:** Approved (brainstorm session 2026-07-21)
**Scope:** First sub-project of M3. Backend only — the React frontend is a separate, later spec against the same APIs.

## Background

M1's original plan deferred four things to M3: the `attendance_records` table, Dashboard/Calendar/Log UI + API, `/api/me/*` self-service, and React frontend scaffolding + Nginx wiring. `attendance_records` was pulled forward into M2 (2026-07-19 decision, since M2's `process_device_event` job cannot function without it) and is already built and tested.

That leaves three genuinely different kinds of work bundled under "M3": backend API endpoints (same proven TDD/subagent-driven-development workflow as M1/M2), a brand-new React frontend (first frontend work in this project, with an existing design system + admin-console prototype already prepared in `docs/FUWA Design System/`), and Nginx/Docker infra glue. These are being split into separate specs. **This document covers the backend API sub-project only.**

"`/api/me/*` self-service" turned out to not be a separate route prefix — the API doc (`docs/API_Doc_Fuwa_AMS_v1.0.md` §4) implements self-service as role-conditional behavior on the *same* admin endpoints (`/api/attendance/daily`, `/api/attendance/calendar`, `/api/attendance/{id}`), not a parallel `/api/me/*` surface.

## Scope

**In scope — 6 endpoints + 1 migration:**

| Endpoint | Method | Notes |
|---|---|---|
| `/api/dashboard/summary` | GET | DIRECTOR/HR only |
| `/api/attendance/daily` | GET | Self-service filtered |
| `/api/attendance/calendar` | GET | Self-service filtered, absent synthesized |
| `/api/attendance/{id}` | GET | Self-service filtered (403 on mismatch, not silent) |
| `/api/attendance/{id}` | PATCH | DIRECTOR/HR, writes `audit_logs` |
| `/api/attendance/manual` | POST | DIRECTOR/HR, writes `audit_logs` |

Plus: `audit_logs` migration (ERD §14 — fully specified there, never migrated; M1 covered employee/org tables, M2 covered device/attendance tables).

**Explicitly deferred to M4** (per M1's original breakdown, confirmed in this brainstorm):
- GPS remote check-in (`POST /api/attendance/remote-checkin`) — thematically closer to Kiosk/alternate-check-in-channel work than to this batch, despite living in the same API doc section.
- Reports + Excel export, Kiosk screen + `visitor_logs`, `finalize_daily_attendance` RQ scheduler job, photo/logo upload.

**Key scoping decision:** the Dashboard/Calendar/Daily-log endpoints must show `absent` for employees with no check-in that day. Rather than pulling `finalize_daily_attendance` (M4-scoped) forward to materialize those rows, **absent status is synthesized at read time**: for each active employee whose shift's `working_days` (ERD `shifts.working_days INTEGER[]`, e.g. `{1,2,3,4,5}` for Mon-Fri, `1=Monday...7=Sunday`) includes the queried date's ISO day-of-week, if no `attendance_records` row exists for that employee/date, report `status: "absent"` computed in the query/service layer, not stored. A day outside the shift's `working_days` (the employee's day off) is simply omitted, not reported as absent. This keeps M3 fully independent of the M4 job — no forward dependency.

## Data model addition

One migration, raw SQL copied verbatim from `docs/fuwa_ams_erd.sql` §14 (same convention as M1/M2's migrations):

```sql
CREATE TABLE audit_logs (
    id          UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    table_name  VARCHAR(100) NOT NULL,
    record_id   UUID         NOT NULL,
    action      VARCHAR(10)  NOT NULL,
    old_values  JSONB,
    new_values  JSONB,
    changed_by  UUID         REFERENCES employees(id) ON DELETE SET NULL,
    changed_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    ip_address  INET,
    user_agent  TEXT,
    CONSTRAINT chk_audit_action CHECK (action IN ('INSERT', 'UPDATE', 'DELETE')),
    CONSTRAINT chk_audit_values CHECK (
        (action = 'INSERT' AND old_values IS NULL)
        OR (action = 'DELETE' AND new_values IS NULL)
        OR action = 'UPDATE'
    )
);
CREATE INDEX idx_audit_table_record ON audit_logs (table_name, record_id);
CREATE INDEX idx_audit_changed_at ON audit_logs (changed_at DESC);
```

A service helper, `write_audit_log(db, table_name, record_id, action, old_values, new_values, changed_by, request)`, is called from both `PATCH /api/attendance/{id}` (`action="UPDATE"`, before/after snapshots) and `POST /api/attendance/manual` (`action="INSERT"`, `old_values=None`). `ip_address`/`user_agent` are pulled from the FastAPI `Request` object.

## Self-service scope-filtering pattern

The API doc specifies two *different* behaviors by endpoint shape, not a uniform rule:

- **List endpoints** (`daily`, `calendar`): EMPLOYEE/GUARD requests are silently narrowed to the caller's own `emp_id` — any other `emp_id`/`dept_id` value passed in query params is ignored, no error.
- **Detail endpoint** (`GET /api/attendance/{id}`): the record either belongs to the caller or it doesn't — an EMPLOYEE/GUARD viewing someone else's record gets `403 FORBIDDEN`, not silent filtering.

Implementation: a shared helper in `attendance_service.py`, `resolve_emp_scope(current_role, current_emp_id, requested_emp_id=None) -> str | None`, used by the two list endpoints (returns the caller's own ID for EMPLOYEE/GUARD, discarding any requested value; passes through unchanged for DIRECTOR/HR). The detail endpoint does not use this helper — it fetches the record first, then explicitly checks `record.employee_id == current_emp_id` for EMPLOYEE/GUARD roles and raises `AppError(403, "FORBIDDEN", ...)` on mismatch, matching the doc's explicit 403 spec (§4.2b).

## Endpoint behavior details

- **`GET /api/dashboard/summary`** — DIRECTOR/HR only, no self-service variant (not defined in the doc). Aggregates today's `attendance_records`: status counts (`on_time`/`late`/`remote`/`absent`), `by_department` breakdown, `shifts_today` counts, and a `recent_checkins` list ordered by `check_in_time DESC`, capped at 10 (not specified in the API doc — picking an explicit default rather than leaving it open, consistent with a "recent activity" dashboard widget).
- **`GET /api/attendance/daily`** — filters by date (default today) + optional `dept_id`/`shift_id`/`status`, paginated (`page`/`per_page`, `per_page` bounded per the Task 4/7 precedent — `ge=1, le=200`). Employees whose shift's `working_days` includes this date and who have no record are synthesized as `absent`; employees whose shift doesn't work this date are omitted entirely.
- **`GET /api/attendance/calendar`** — same synthesis, across a month × all matching employees (the pricier query of the batch, and the source of the response's `working_days` array — the set of calendar days in the month that are a working day for *at least one* returned employee's shift, per the API doc's example). Each day's cell includes the record `id` (for the detail popup) or `null` when synthesized; days outside an individual employee's own shift `working_days` are omitted from that employee's `calendar` map.
- **`GET /api/attendance/{id}`** — fetch + scope check per above; `404` if the record doesn't exist.
- **`PATCH /api/attendance/{id}`** — updates `check_in_time`/`check_out_time`/`note`; re-derives `status` via Task 9's existing `calculate_status()` (reused, not reimplemented); `400 INVALID_TIME_RANGE` if `check_in_time >= check_out_time`; writes an audit log with before/after snapshots.
- **`POST /api/attendance/manual`** — creates a new record with `type="manual"`; same `calculate_status()` reuse; `409 DUPLICATE_RECORD` on the existing `uq_attendance_per_shift_day` constraint (same pattern as Task 9's race-safe upsert); writes an audit log with `action="INSERT"`.

## Testing approach

Same TDD pattern as every M1/M2 task: real Postgres via the existing savepoint-isolated `db_session`/`client` fixtures, no mocks. One test file per resource area (`test_dashboard.py`, `test_attendance.py`). Coverage includes the happy path plus every edge case the API doc calls out: self-service silent-narrowing (list endpoints) vs. 403 (detail endpoint), absent synthesis for missing records, `409 DUPLICATE_RECORD`, `400 INVALID_TIME_RANGE`, and audit-log rows actually being written on edit/manual-entry.

Implementation follows the same subagent-driven-development process used for M2: task-by-task plan, implementer + reviewer per task, whole-branch review at the end.
