# Instructions for coding agents

## Architecture
Pattern: MVC with an explicit service layer (Flask + SQLAlchemy, server-side Jinja templates).

| Layer | Location | Responsibility |
|---|---|---|
| Model | `app/models/` | Tables, columns, database constraints |
| View | `app/templates/`, `app/static/`, `app/presentation.py` | Rendering only |
| Controller | `app/controllers/` | HTTP, authentication, role checks, calling services |
| Service | `app/services/` | Business rules, queries, transactions, locking |

## Business rules
- R1-R7 live only in `app/services/` (registration_service.py: R1-R5; event_service.py: R6, R7).
- R1: confirmed registrations never exceed capacity.
- R2: when full, new registrations join the end of the waiting list.
- R3: a freed seat goes to the first waitlisted student automatically.
- R4: one registration per student per event (also a unique constraint).
- R5: no register/cancel after the event starts.
- R6: capacity cannot drop below the confirmed count.
- R7: cancelled events leave the public list but stay in students' My Events.

## Database access
- Controllers and templates never query the database directly; they call services.
- Exception: templates may read relationships of objects handed to them (`event.organizer.full_name`).
- Every check-then-write uses `locking.transaction()` and `locking.lock()`.
- Lock order: user first, then events by ascending id.
- Never delete events; set `is_cancelled`.
- No raw SQL built from user input.

## Security
- Access control is enforced on the server (`role_required`, ownership checks in services).
- Every state change is a POST with a CSRF token.
- Each user has exactly one role. Public sign-up creates students only.
- No secrets in the repository; configuration comes from environment variables.

## Testing
- Command: `pytest`
- Every business rule has at least one test named `test_rN_...`.
- Locking changes must pass on SQLite and PostgreSQL (`TEST_DATABASE_URL`).
- Get the time from `services/clock.py` so tests can control it.

## Coding standards
- PEP 8, small functions, short docstrings where intent is not obvious.
- Code and comments in English; user interface in Persian (RTL).
- Services raise the errors in `services/errors.py`; controllers translate them.
