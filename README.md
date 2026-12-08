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
