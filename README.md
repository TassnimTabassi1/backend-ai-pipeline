# Task API — FastAPI + Postgres in Docker + Supabase Auth

A small CRUD API for a to-do list, built with **Python** and **FastAPI** for the FlyRank Internship — Backend Track.

The same API has used three kinds of storage:

| Assignment | Where tasks live |
|---|---|
| A1 | a Python list in memory (lost on restart) |
| A2 | a SQLite file `tasks.db` |
| A3 | PostgreSQL running in a Docker container |
| A4 | + user accounts with Supabase Auth and protected routes (JWT) |

**A17 — Put an LLM behind your API:** `POST /enrich` (see the A17 section below and [`JOB-CARD.md`](./JOB-CARD.md)).
Three environment variables (`LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`) are the only difference between a model running on my laptop (Ollama) and one running in a datacentre (OpenRouter), which is why the provider is never hard-coded.

**A9 — The polite scraper** lives in its own folder: see [`scraper/README.md`](./scraper/README.md).

## Run everything (one command)

Requirements: Docker Desktop.

~~~bash
git clone https://github.com/TassnimTabassi1/todo-api.git
cd todo-api
cp .env.example .env        # Windows cmd: copy .env.example .env
docker compose up --build
~~~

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
| `auth.py` | **the only file that talks to Supabase Auth** + the reusable guard `get_current_user` |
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

~~~
$ curl -i -X POST http://localhost:8000/tasks -H "Content-Type: application/json" -d '{"title":"Buy bread"}'
HTTP/1.1 201 Created
date: Wed, 09 Dec 2026 16:23:20 GMT
server: uvicorn
content-length: 41
content-type: application/json

{"id":6,"title":"Buy bread","done":false}
~~~

## A4 — Authentication with Supabase

Users sign up and log in through **Supabase Auth** (the Identity Provider). Supabase stores the accounts, hashes the passwords and signs the tokens. This API never stores a password: it only forwards credentials to Supabase and **verifies the JWT** that clients send back in the header `Authorization: Bearer <token>`.

### Setup (once)

1. Create a free project on [supabase.com](https://supabase.com).
2. In **Authentication → Sign In / Providers → Email**, turn **Confirm email** off (practice project only), so a new user can log in right away.
3. In **Project Settings → API**, copy the **Project URL** and the **anon** key (never the `service_role` key).
4. Put them in `.env` (copied from `.env.example`, git-ignored):

~~~
SUPABASE_URL=https://your-project-id.supabase.co
SUPABASE_KEY=your-anon-key
~~~

Then run everything with `docker compose up --build`. The log shows `Server running and connected to Supabase`.

### Auth endpoints

| Method | Path | Auth needed? | Success | Errors |
|---|---|---|---|---|
| POST | `/auth/signup` | no | 201 + user | 400 (missing email/password) |
| POST | `/auth/login` | no | 200 + `access_token`, `refresh_token` | 400 (missing fields), 401 (wrong credentials) |
| POST | `/auth/logout` | **yes** (Bearer token) | 204 | 401 |
| GET | `/public/info` | no | 200 | — |
| GET | `/protected/profile` | **yes** (Bearer token) | 200 + id, email, created_at | 401 |
| GET | `/protected/dashboard` | **yes** (Bearer token) | 200 | 401 |

401 messages: `{"error": "Access token required"}` when no/malformed token, `{"error": "Invalid or expired token"}` when Supabase rejects it.

### How the guard works

`auth.py` contains one FastAPI **dependency**, `get_current_user`. Every protected route uses it with `Depends(auth.get_current_user)`:

1. it reads the `Authorization: Bearer <token>` header (FastAPI `HTTPBearer`) → no token = **401**;
2. it asks Supabase `auth.get_user(token)` if the token is real → expired or changed token = **401**;
3. otherwise it gives the user to the route, which then runs.

`/protected/dashboard` was added with **zero new auth code**, only `Depends(auth.get_current_user)`, which proves the guard is reusable. `HTTPBearer` also adds the **Authorize** padlock in Swagger.

### Swagger with the padlock

At `http://localhost:8000/docs`: log in with `POST /auth/login`, copy the `access_token`, click **Authorize**, paste it, then **Try it out** on `GET /protected/profile`.

![Swagger UI with the Authorize padlock](./swagger-auth-screenshot.png)

## Data in the database

Result of `docker compose exec db psql -U postgres -d tasks -c "SELECT * FROM tasks;"` after a full `docker compose down` then `up`:

![Tasks in Postgres](./postgres-screenshot.png)

## Persistence check (how I proved it)

1. With the stack running, I created the task "I survive restarts" with `POST /tasks`.
2. `docker compose down` (stops and removes both containers).
3. `docker compose up -d` again, then `GET /tasks` still showed "I survive restarts" (id 7).

The data survives because Postgres writes it to the named volume `taskdata`, which is not deleted by `docker compose down` (only `docker compose down -v` deletes it).

## Did the service and routes change? (honest answer)

In A2 the SQL was written directly inside each route. For A3 I moved all database code into one file, `repository.py`, and the routes now just call it (`repo.list_tasks()`, `repo.create_task(...)`, ...). So the route **code** changed once, but the API **behaviour** did not: same paths, same JSON, same status codes. From now on, changing the storage again only means changing `repository.py`.

One small fix while doing this: `PUT` now accepts `title` and/or `done` (a missing field keeps its old value), and `done` is always returned as `true`/`false`.

## Swagger UI

Interactive docs at `http://localhost:8000/docs` (auto-generated by FastAPI).

![Swagger UI showing all endpoints](./swagger-screenshot.png)
## A17 — `POST /enrich` (LLM behind the API)

Test it in 5 seconds (with `LLM_STUB=1` no model is called):

~~~bash
# valid -> 200 + JSON matching the schema
curl -i -X POST http://localhost:8000/enrich -H "Content-Type: application/json" -d '{"title":"A Light in the Attic","description":"A classic collection of funny poems and drawings for children."}'

# broken (missing description) -> 400 naming the field, no model call
curl -i -X POST http://localhost:8000/enrich -H "Content-Type: application/json" -d '{"title":"A Light in the Attic"}'
~~~
