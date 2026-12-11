"""A7 - Your first background job (FastAPI + Inngest)."""
import datetime
import logging
import uuid

import fastapi
import inngest
import inngest.fast_api
from fastapi.responses import JSONResponse
from pydantic import BaseModel

logger = logging.getLogger("uvicorn.inngest")
logger.setLevel(logging.INFO)

app = fastapi.FastAPI(title="Report API")

# The worker in the "separate room". is_production=False = talk to the local Dev Server (no keys).
inngest_client = inngest.Inngest(app_id="report-api", is_production=False, logger=logger)

# In-memory "database" of reports: forgets everything on restart (same lesson as A1, not a bug).
reports: dict[str, dict] = {}


class ReportRequest(BaseModel):
    topic: str | None = None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/reports", status_code=202)
async def create_report(body: ReportRequest | None = None):
    """The fast door: save the order, send an event, answer 202 at once. No slow work here."""
    # Wrong input is rejected at the door: 400, and NO event is sent (a retry would not fix it).
    if body is None or not body.topic or not body.topic.strip():
        return JSONResponse(status_code=400, content={"error": "topic is required"})
    report_id = uuid.uuid4().hex[:8]
    reports[report_id] = {"id": report_id, "topic": body.topic, "status": "pending"}
    await inngest_client.send(
        inngest.Event(name="report/requested", data={"id": report_id, "topic": body.topic})
    )
    return {"id": report_id, "status": "pending"}


@app.get("/reports")
def list_reports():
    """Extra: the control panel - every report and its status."""
    return list(reports.values())


@app.get("/reports/{report_id}")
def get_report(report_id: str):
    """Status endpoint: pending first, done + result later (eventual consistency)."""
    if report_id not in reports:
        return JSONResponse(status_code=404, content={"error": f"Report {report_id} not found"})
    return reports[report_id]


# --- Background functions ---------------------------------------------------

@inngest_client.create_function(
    fn_id="say-hello",
    trigger=inngest.TriggerEvent(event="test/hello"),
)
async def say_hello(ctx: inngest.Context) -> str:
    await ctx.step.sleep("wait-5-seconds", datetime.timedelta(seconds=5))
    return "Hello from the background!"


async def mark_failed(ctx: inngest.Context) -> None:
    """Runs once when make-report has used all its attempts: the status endpoint then says 'failed'."""
    original = ctx.event.data["event"]["data"]
    report = reports.get(original["id"])
    if report:
        report["status"] = "failed"
        report["error"] = ctx.event.data["error"]["message"]


@inngest_client.create_function(
    fn_id="make-report",
    trigger=inngest.TriggerEvent(event="report/requested"),
    idempotency="event.data.id",  # same report id twice within 24 h -> Inngest starts only ONE run
    retries=2,  # 1 attempt + 2 retries = 3 attempts, with a longer wait each time (backoff)
    on_failure=mark_failed,
)
async def make_report(ctx: inngest.Context) -> str:
    report_id = ctx.event.data["id"]
    topic = ctx.event.data["topic"]

    # Step 1: a stand-in for the real slow work (an AI call, a big export...)
    await ctx.step.sleep("do-the-slow-work", datetime.timedelta(seconds=8))

    # Step 2: build the result and save it
    async def build_report() -> str:
        if reports.get(report_id, {}).get("status") == "done":
            return "already built, skipped"  # second safety net: never build the same report twice
        if topic == "fail":
            raise Exception("The report oven is broken!")
        result = f"Report about {topic}: 3 key facts, 1 chart, 0 surprises."
        reports[report_id] = {"id": report_id, "topic": topic, "status": "done", "result": result}
        return result

    return await ctx.step.run("build-report", build_report)


@inngest_client.create_function(
    fn_id="heartbeat",
    trigger=inngest.TriggerCron(cron="* * * * *"),  # every minute (testing only; real one: daily)
)
async def heartbeat(ctx: inngest.Context) -> str:
    """No endpoint, no event: the clock is the only trigger."""
    counts = {s: sum(1 for r in reports.values() if r["status"] == s) for s in ("pending", "done", "failed")}
    line = f"heartbeat: {counts['pending']} pending, {counts['done']} done, {counts['failed']} failed"
    print(line, flush=True)  # shows in the API terminal
    return line  # shows as the run's output in the dashboard


# Inngest calls our functions through this path: /api/inngest
inngest.fast_api.serve(app, inngest_client, [say_hello, make_report, heartbeat])
