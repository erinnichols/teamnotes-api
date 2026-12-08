# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

`teamnotes-api` is a REST backend for note-taking shared among small teams. It's a take-home interview project, so keep scope simple. The author makes the design decisions and does the git commits. Don't commit or push unless asked.

Stack: Django 6, django-ninja, PostgreSQL (psycopg 3), pytest-django. Dependencies are managed with `uv` (`pyproject.toml` plus `uv.lock`).

## Commands

Everything runs through Docker Compose via Make. Postgres isn't published on the host, so run Django and pytest in the containers, not with a bare `uv run`.

```sh
make up              # build and start db + web (http://localhost:8000, Swagger at /api/docs)
make down
make test            # full suite (rebuilds the image first)
make test ARGS="tests/test_notes.py::test_stale_update_conflicts_and_returns_current_note"   # single test
make test ARGS="-k search"
make makemigrations
make migrate
make shell
make superuser       # for the Django admin at /admin/
make logs
```

The repo is bind-mounted into `web` and gunicorn runs with `--reload`, so code changes apply without a rebuild. After a change to `pyproject.toml` or `uv.lock`, run `make up` (or `make test`) to rebuild the image. The Python environment lives at `/opt/venv` in the image, outside the mounted `/app`, so the host `.venv` doesn't shadow it.

Add dependencies with `uv add <pkg>`, which updates `pyproject.toml` and `uv.lock`. Don't maintain a `requirements.txt`.

## Architecture

The Django project is `notes/` (settings, urls). All API code is in the `api/` app, mounted at `/api/`.

- **Auth:** every endpoint requires a bearer token by default (`NinjaAPI(auth=token_auth)` in `api/api.py`). Only `/register` and `/login` set `auth=None`. Tokens are rows in `api.Token` (one per user, no expiry), checked by `api/auth.py`. Endpoints read the user from `request.auth`.
- **Tenancy:** `Team` and `Membership(user, team, role)` with roles `member` and `admin`. A `Note` belongs to a team and records `author` and `updated_by`. All access checks live in `api/permissions.py`:
  - `get_membership` and `require_team_admin` check team access.
  - `notes_for(user)` and `get_note` scope every note query to the user's teams.
  - Anything the user isn't allowed to see returns 404, not 403, so existence isn't leaked. A 403 is only for members who lack the role (for example a non-admin adding a member).
  - New note endpoints must go through `notes_for` or `get_note`, never `Note.objects` directly.
- **Concurrent edits:** `Note.version` implements optimistic concurrency. The client sends the `version` it read in the `PUT` body. `update_note` in `api/notes.py` does a compare-and-set `UPDATE ... WHERE version=...` with `F('version') + 1`. A stale version returns 409 with the current note. `.update()` bypasses `auto_now`, so `updated_at` is set explicitly. `select_for_update` isn't used, because a row lock can't protect a read-modify-write that spans two requests.
- **Notes list:** `GET /teams/{id}/notes` is paginated (`{items, count}`, `limit`/`offset`). It filters by `?tag=` (a GIN-indexed `ArrayField`) and `?q=` (`SearchVector` over title and body, computed at query time with no stored column).
- **Routers:** `api/api.py` holds auth endpoints and registers `api/teams.py` (at `/teams`) and `api/notes.py` (at the root, since it serves both `/teams/{id}/notes` and `/notes/{id}`). Pydantic schemas are in `api/schemas.py`.

## Testing

Tests in `tests/` run against real Postgres in compose, not SQLite, because the models use `ArrayField` and full-text search. `tests/conftest.py` provides a `make_user(username)` fixture that returns `(user, auth_headers)`. Write tests with the Django `client` and `headers=...`. Cross-team access tests are important, since authorization leaks are the main risk.

## Config

Settings read `DATABASE_URL` (via `dj-database-url`), `SECRET_KEY` and `DEBUG` from the environment. Compose sets them for `web`. The defaults point at a local Postgres.
