"""A7 - Your first background job (FastAPI + Inngest)."""
import datetime
import logging

import fastapi
import inngest
import inngest.fast_api

logger = logging.getLogger("uvicorn.inngest")
logger.setLevel(logging.INFO)

app = fastapi.FastAPI(title="Report API")

# The worker in the "separate room". is_production=False = talk to the local Dev Server (no keys).
inngest_client = inngest.Inngest(app_id="report-api", is_production=False, logger=logger)


@app.get("/health")
def health():
    return {"status": "ok"}


# --- Background functions ---------------------------------------------------

@inngest_client.create_function(
    fn_id="say-hello",
    trigger=inngest.TriggerEvent(event="test/hello"),
)
async def say_hello(ctx: inngest.Context) -> str:
    await ctx.step.sleep("wait-5-seconds", datetime.timedelta(seconds=5))
    return "Hello from the background!"


# Inngest calls our functions through this path: /api/inngest
inngest.fast_api.serve(app, inngest_client, [say_hello])
