# Task API — CRUD API (FastAPI + Postgres in Docker)

A small CRUD API for a to-do list, built with **Python** and **FastAPI** for the FlyRank Internship — Backend Track.

The same API has used three kinds of storage:

| Assignment | Where tasks live |
|---|---|
| A1 | a Python list in memory (lost on restart) |
| A2 | a SQLite file `tasks.db` |
| **A3 (now)** | **PostgreSQL running in a Docker container** |

## Run everything (one command)

Requirements: Docker Desktop.

```bash
git clone https://github.com/TassnimTabassi1/todo-api.git
cd todo-api
cp .env.example .env        # Windows cmd: copy .env.example .env
docker compose up --build
```

Then open `http://localhost:8000/tasks` or the Swagger UI at `http://localhost:8000/docs`.

On first start the app creates the `tasks` table and seeds 3 example tasks (only if the table is empty).

## Configuration (`.env`)

The database password is never written in the code. It comes from `.env`, which is git-ignored. `.env.example` is committed with the keys to set:

| Variable | Meaning |
|---|---|
| `POSTGRES_USER` | database user |
| `POSTGRES_PASSWORD` | database password |
| `POSTGRES_DB` | database name (`tasks`) |
| `DATABASE_URL` | connection string, used only when you run the app without Docker (`localhost`). Inside compose, the app uses the host `db` (the service name). |

## Files

| File | Role |
|---|---|
| `main.py` | routes (the API) |
| `repository.py` | **the only file that talks to the database** (parameterized SQL with `%s`) |
| `Dockerfile` | builds the app image |
| `compose.yaml` | starts `api` + `db` (Postgres 16 with a volume `taskdata`) |
| `.env.example` | variables to copy into `.env` |

## Endpoints

| Method | Path | Description | Success | Errors |
|--------|------|--------------|---------|--------|
| GET | `/` | API info | 200 | — |
| GET | `/health` | Health check | 200 | — |
| GET | `/tasks` | List all tasks | 200 | — |
| GET | `/tasks/{id}` | Get one task | 200 | 404 |
| POST | `/tasks` | Create a task | 201 | 400 (missing/empty title) |
| PUT | `/tasks/{id}` | Update title and/or done | 200 | 400, 404 |
| DELETE | `/tasks/{id}` | Delete a task | 204 | 404 |

Errors always look like `{"error": "message"}`.

## Example (curl -i)

```
$ curl -i -X POST http://localhost:8000/tasks -H "Content-Type: application/json" -d '{"title":"Buy bread"}'
HTTP/1.1 201 Created
date: Wed, 09 Dec 2026 16:23:20 GMT
server: