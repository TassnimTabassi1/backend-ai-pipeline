# A7 — Your first background job

A small report API where the **slow work happens in a background job**: `POST /reports` answers instantly with `202`, an Inngest function does the ~8-second work, and `GET /reports/<id>` reports the status. A cron function runs every minute on the clock alone.

**Lane:** Python · FastAPI · Inngest (Python SDK) · Inngest Dev Server (local, no account, no card)

## Run it (two terminals)

~~~bash
cd background-job
pip install -r requirements.txt
~~~

Terminal 1, the API:

~~~bash
python -m uvicorn main:app --port 8000
~~~

Terminal 2, the Inngest Dev Server + dashboard (http://localhost:8288):

~~~bash
npx inngest-cli@latest dev -u http://localhost:8000/api/inngest
~~~

Then:

~~~bash
curl -i -X POST http://localhost:8000/reports -H "Content-Type: application/json" -d '{"topic":"cats"}'
curl -i http://localhost:8000/reports/<id>      # pending, then done ~10 s later
~~~

The reports live in an in-memory dictionary: they disappear when the API restarts (same lesson as A1, not a bug).

## Endpoints

| Method | Path | Result |
|---|---|---|
| GET | `/health` | `200 {"status":"ok"}` |
| POST | `/reports` | body `{"topic": "..."}` → `202 {"id", "status":"pending"}` at once · missing/empty topic → `400`, no job created |
| GET | `/reports/<id>` | `pending` → `done` + `result` (or `failed` + `error`) · unknown id → `404` |
| GET | `/reports` | all reports and their statuses (extra) |
| — | `/api/inngest` | where the Dev Server calls my functions |

## The three functions

| Function | Trigger | What it does |
|---|---|---|
| `say-hello` | event `test/hello` | sleeps 5 s (`step.sleep`), returns "Hello from the background!" |
| `make-report` | event `report/requested` | step 1 `do-the-slow-work` sleeps 8 s · step 2 `build-report` builds the result and saves it with `status: "done"` · `retries=2` · topic `"fail"` raises *"The report oven is broken!"* · after the last attempt, `on_failure` sets `status: "failed"` |
| `heartbeat` | cron `* * * * *` (every minute) | logs one line: how many reports are pending / done / failed |

## Proof: 202, then poll

PROOF_HERE

## Stage 3 — retry or reject?

A **wrong input** (no topic) is rejected at the door with `400` and no job is created, because trying the same bad request again would fail the same way forever; a **retry** is only for a **wrong moment** (network drop, a service hiccup), where the same work can succeed a few seconds later.

With topic `"fail"`, the dashboard shows attempt 1 failed → wait → attempt 2 → wait (longer: **backoff**) → attempt 3 → the run ends **Failed**, and `GET /reports/<id>` then says `failed`.

## Stage 4 — cron

- Every day at 08:00: `0 8 * * *`
- Every Sunday at 22:00: `0 22 * * 0`

The heartbeat here uses `* * * * *` (every minute) only for testing. Servers usually run cron in **UTC**, so 08:00 UTC is 09:00 in Tunisia.

## Dashboard

DASHBOARD_HERE

## Extras

- `GET /reports`: the control panel, every report and its status.
- **Idempotency (stretch):** `make-report` has `idempotency="event.data.id"`, so if the same `report/requested` event arrives twice with the same id, Inngest starts only one run. Inside `build-report`, a status check also skips a report that is already `done`. Jobs must survive running twice because in real systems events are sent again (a retry, a double click, a network timeout where the first send actually worked), and the customer must still get one report, not two.
