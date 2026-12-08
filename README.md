# teamnotes-api

A REST backend for a note-taking service shared among several small teams.

**Stack:** Django, django-ninja, PostgreSQL (psycopg), pytest-django. Runs in Docker via docker-compose, with Make targets as the entry point.

## Running it

> TODO: fill in once the Makefile and compose file exist.

```sh
make up      # build and start the API and Postgres
make test    # run the test suite
make down    # stop everything
```

## API overview

> TODO: list endpoints, the auth flow, and a sample request.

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

## Design choices

### 1. Tenancy: teams and scoped queries

> TODO: why notes belong to teams, how access is scoped in one place, and why cross-team access returns 404 instead of 403.

### 2. Concurrent edits: optimistic concurrency

> TODO: the `version` field sent in the request body, 409 on a stale version, and why `select_for_update` alone is not enough across requests. Mention the `If-Match`/ETag alternative.

### 3. Auth, search, and tags

> TODO: plain DB token vs JWT, Postgres full-text search with `SearchVector`, and tags as an `ArrayField`.

## What I'd change or add with more time

> TODO. Candidates: revision history and restore, per-note sharing and roles, `If-Match`/ETag, token expiry, rate limiting.

## Testing

> TODO: how to run all tests and a single test.
