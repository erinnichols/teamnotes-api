# teamnotes-api

A REST backend for a note-taking service shared among several small teams.

**Stack:** Django, django-ninja, PostgreSQL (psycopg), pytest-django. Runs in Docker via docker-compose, with Make targets as the entry point.

## Running it

Requires Docker with Compose, and Make. Nothing else needs to be installed locally.

```sh
make up            # build and start Postgres and the API
make superuser     # optional: create a user for the Django admin
make logs          # follow the API logs
make down          # stop everything
```

The API is at http://localhost:8000/api/ and interactive Swagger docs are at http://localhost:8000/api/docs. The Django admin is at http://localhost:8000/admin/.

Migrations run automatically on startup. After editing models, run `make makemigrations`. Other helpers: `make migrate` and `make shell`.

The repository is mounted into the container and gunicorn runs with `--reload`, so code changes apply without a rebuild. After changing dependencies in `pyproject.toml`, run `make up` again to rebuild the image.

Configuration comes from the environment (`DATABASE_URL`, `SECRET_KEY`, `DEBUG`). `docker-compose.yaml` sets development values, which are not suitable for production.

## API overview

All routes are under `/api`. Everything except `/register` and `/login` needs `Authorization: Bearer <token>`.

| Method | Path | Purpose |
|---|---|---|
| POST | `/register` | Create a user, returns a token |
| POST | `/login` | Returns the user's token |
| GET | `/me` | The current user |
| POST | `/teams` | Create a team (creator becomes admin) |
| GET | `/teams` | Teams you belong to, with your role |
| GET | `/teams/{id}/members` | Members of a team you belong to, with roles |
| POST | `/teams/{id}/members` | Add a user by username (team admins only) |
| POST | `/teams/{id}/notes` | Create a note |
| GET | `/teams/{id}/notes` | List notes. Query: `tag`, `q`, `limit`, `offset` |
| GET | `/notes/{id}` | Get a note |
| PUT | `/notes/{id}` | Update a note (body includes `version`) |
| DELETE | `/notes/{id}` | Delete a note (author or team admin) |

Sample session:

```sh
curl -X POST localhost:8000/api/register -H 'Content-Type: application/json' \
  -d '{"username": "erin", "password": "a-long-passphrase"}'
# {"token": "..."}

curl -X POST localhost:8000/api/teams -H 'Authorization: Bearer <token>' \
  -H 'Content-Type: application/json' -d '{"name": "Platform"}'

curl -X POST localhost:8000/api/teams/1/notes -H 'Authorization: Bearer <token>' \
  -H 'Content-Type: application/json' \
  -d '{"title": "Standup", "body": "Ship it", "tags": ["meeting"]}'
```

Status codes: `401` bad or missing token, `403` you're a member but lack the role, `404` not found *or* not yours, `409` duplicate name or stale `version`.

Full interactive docs are at `/api/docs` when running.

## Flows

### Authentication

Every endpoint requires a bearer token except `/register` and `/login`.

```mermaid
flowchart TD
    A[Client] -->|POST /api/register| R{Valid and unused username?}
    R -->|weak password| R400[400 Bad Request]
    R -->|username taken| R409[409 Conflict]
    R -->|yes| T[Create user and Token row]
    A -->|POST /api/login| L{Credentials correct?}
    L -->|no| L401[401 Unauthorized]
    L -->|yes| T2[Get or create Token row]
    T --> K[Return token]
    T2 --> K
    K --> C[Client stores token]
    C -->|Authorization: Bearer token| E[Any other endpoint]
    E --> V{Token exists and user active?}
    V -->|no| V401[401 Unauthorized]
    V -->|yes| H[request.auth = User, run handler]
```

### Reading or creating a note

Team membership is checked before anything else. Note lookups go through one scoped queryset, so a note in a team you don't belong to looks the same as a note that doesn't exist.

```mermaid
flowchart TD
    A[Authenticated request] --> B{Which endpoint?}
    B -->|POST or GET /teams/id/notes| M{Member of team id?}
    B -->|GET, PUT or DELETE /notes/id| S[Look up note in notes_for user]
    M -->|no| N404[404 Not Found]
    M -->|yes| OK[Create or list the team's notes]
    S --> F{Found?}
    F -->|no: missing, or in another team| N404
    F -->|yes| H[Handle request]
```

### Updating a note

The client sends the `version` it last read. The update only applies if the version in the database still matches.

```mermaid
flowchart TD
    A[PUT /notes/id with fields and version] --> B[Look up note in notes_for user]
    B -->|not found| N404[404 Not Found]
    B -->|found| C["UPDATE ... WHERE id AND version = sent version, set version = version + 1"]
    C --> D{Rows updated?}
    D -->|1| OK[200 with the updated note]
    D -->|0: someone edited first| CF[409 with the current note]
    CF --> M[Client merges and retries with the new version]
```

### Why a version, not just a row lock

`select_for_update` only holds a lock for the length of one request, so it can't stop this:

```mermaid
sequenceDiagram
    participant Alice
    participant API
    participant Bob
    Alice->>API: GET note (version 1)
    Bob->>API: GET note (version 1)
    Bob->>API: PUT edit, version 1
    API-->>Bob: 200 (now version 2)
    Alice->>API: PUT edit, version 1
    API-->>Alice: 409 with Bob's version 2
    Note over Alice,API: Without the version check, Alice's save would silently overwrite Bob's.
```

## Assumptions

The prompt leaves several things open, so these are the readings I chose.

- **Teams are isolated.** The prompt says the service is "used and shared amongst several small teams" but doesn't say whether teams can see each other's notes. I assumed they can't.
- **Teams are a first-class concept.** Notes belong to a team, not just a user. Other readings: personal notes with per-note sharing, or one shared workspace for everyone.
- **Shared editing.** Any team member can read and edit any note in their team. Only the author or a team admin can delete.
- **Users and teams.** Anyone can register. A user can belong to several teams. Team creators become admins, and admins add members by username (no invites or approval flow).
- **Out of scope:** partial updates (`PUT` replaces the whole note), attachments, real-time collaboration, revision history, and notifications.

## Design choices

### 1. Tenancy: teams and scoped queries

- **Isolated teams:** each note belongs to a single team, and a user can only view, create, or edit notes in teams they belong to.
- **Models:** `Team`, `Membership(user, team, role)`, and notes owned by a team with `author` and `updated_by`. I considered notes owned by users with per-note sharing (more flexible, but more complex to build), and a flat list with no teams.
- **One chokepoint:** every note query goes through `notes_for(user)` / `get_note`, so a new endpoint can't forget the filter. The alternative, filtering in each view, makes it easy to miss one.
- **Users with notes can't be deleted:** a note's `author` and `updated_by` use `on_delete=PROTECT`. Deleting a user who wrote or last edited a note fails, instead of deleting the team's notes with them (`CASCADE`) or leaving notes with no author (`SET_NULL`). To remove someone, set `is_active=False`; token auth already rejects inactive users.
- **404, not 403:** a non-member can't tell whether a note or team exists. I only return 403 to members who lack a role.
- **Tests:** cross-team access is tested on every note route.
- **Tradeoff:** roles are limited to `member` or `admin`, and any member can edit any team note. I kept integer IDs rather than UUIDs, because the team-scoped queries are the real protection against data leakage (see "What I'd change").

### 2. Concurrent edits: optimistic concurrency

- **The problem:** shared notes mean several people can edit at once, and a naive `PUT` silently overwrites the first save. See the sequence diagram above.
- **Why not `select_for_update`:** it only holds a lock for one request's transaction, so it can't protect a read, then human edit, then write across multiple requests. It's better suited to a read-modify-write that happens entirely inside one request.
- **What I did:** an integer `version` on `Note`. The client sends the version it read in the body, and the update is a single compare-and-set `UPDATE ... WHERE version = ...` with `F('version') + 1`. If no rows are updated, the response is `409` with the current note.
- **Why this approach:** no locks are held between requests and there's no extra round trip, and the `409` body gives the client what it needs to let the user merge or retry.
- **Alternatives:** `If-Match`/ETag headers (more idiomatic HTTP; I chose a body field for simplicity and ease of reading); full revision history (more complete, but much more to build).
- **Limits:** whole-note granularity, so edits to different fields still conflict, and the server doesn't merge or store drafts.

### 3. Auth, search, and tags

- **Auth: DB-backed token over JWT.** Tokens are rows, so they can be revoked by deleting one, and there are no signing keys to manage. The cost is a DB lookup per request. I rejected JWT because stateless tokens can't be revoked before expiry without adding state anyway.
- **Auth: gaps.** No expiry or rotation, no logout endpoint, and `/register` is open to anyone.
- **Search: Postgres full-text via `SearchVector`.** It's a good reason to use Postgres, and it handles stemming and `websearch` syntax. I compute it at query time instead of storing a column, to avoid keeping it in sync. The tradeoff is no ranking and no index yet.
- **Tags: `ArrayField` with a GIN index.** Simple, no join, and indexed for containment filters. I rejected a separate `Tag` model, which would be needed for per-tag metadata or renaming a tag everywhere.
- **Tags: normalized on write.** Tags are stripped, lowercased and deduplicated, so `Work` and `work` are one tag. The `?tag=` filter is lowercased the same way.
- **Pagination:** limit/offset via Ninja. This is fine at this scale; cursor pagination would be better for large or fast-changing lists.

## What I'd change or add with more time

- **Add:** revision history with restore (builds on the `version` field); a GIN expression index and ranking for search; token expiry, rotation and logout; rate limiting on `/login` and `/register`.
- **Add:** remove members and change roles, and guard against removing a team's last admin; per-note visibility (private vs team); `PATCH` for partial updates.
- **Change:** `If-Match`/ETag instead of a body `version`; a public UUID `public_id` for unguessable URLs (scoping already blocks access, so this is defense in depth); cursor pagination; a production Docker image (the current one includes dev dependencies and runs with `--reload`).
- **Stop or avoid:** open self-registration if this were not a demo; the insecure `DEBUG` and `SECRET_KEY` defaults in settings.
- **Testing:** concurrent-write tests that actually race two requests, and tests against search ranking.

## Testing

Tests run against a real Postgres in Docker, not SQLite, because the models use `ArrayField` and full-text search.

```sh
make test                                                   # full suite
make test ARGS="tests/test_notes.py"                        # one file
make test ARGS="tests/test_notes.py::test_delete_by_author" # one test
make test ARGS="-k search"                                  # tests matching a name
```

`make test` rebuilds the image first, so it picks up dependency changes. The tests cover authentication, team membership rules, cross-team access (which must return 404), search, tag filtering, pagination, and the version conflict on update.

## How I used AI

I used Claude Code to help write code and tests and to review the project before submitting. I made the scope and design decisions myself. [`CLAUDE.md`](CLAUDE.md) is the guidance I gave it: how to run things, the architecture, and rules such as routing every note query through `notes_for`.
