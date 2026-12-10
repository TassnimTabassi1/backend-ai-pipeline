"""A17: everything that talks to the LLM lives here."""
import json
import os
import random
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import openai
from openai import OpenAI

PROMPT_VERSION = "enrich-v1"
PROMPT = (Path(__file__).resolve().parent.parent / "prompts" / f"{PROMPT_VERSION}.md").read_text(encoding="utf-8")

TIMEOUT_SECONDS = 30.0  # the SDK default is 10 minutes: far too long for an HTTP endpoint
MAX_ATTEMPTS = 3  # 1 call + 2 retries, only for timeouts, network errors, 429 and 5xx


class LLMError(Exception):
    """The provider failed in a way we can't fix by retrying. status_code = what our API returns."""

    def __init__(self, status_code, message):
        super().__init__(message)
        self.status_code = status_code


def get_client():
    # max_retries=0: the SDK would silently retry twice on its own. We use our own retry rules below.
    return OpenAI(
        base_url=os.environ["LLM_BASE_URL"],
        api_key=os.environ["LLM_API_KEY"],
        timeout=TIMEOUT_SECONDS,
        max_retries=0,
    )


def build_messages(title, description):
    # The instructions go in the system message. The book (untrusted data) goes in a
    # separate user message, JSON-encoded so it cannot break out of its quotes.
    book = json.dumps({"title": title, "description": description}, ensure_ascii=False)
    return [
        {"role": "system", "content": PROMPT},
        {"role": "user", "content": f"Book: {book}"},
    ]


def retry_after_seconds(error):
    """Reads the Retry-After header of a 429: either a number of seconds or an HTTP date."""
    value = error.response.headers.get("retry-after") if error.response is not None else None
    if not value:
        return None
    try:
        return float(value)
    except ValueError:
        try:
            return max(0.0, (parsedate_to_datetime(value) - datetime.now(timezone.utc)).total_seconds())
        except (TypeError, ValueError):
            return None


def log_call(**fields):
    """One structured log line per model call, printed to stdout (the cost log)."""
    print(json.dumps({"event": "llm_call", "prompt_version": PROMPT_VERSION, **fields}), flush=True)


def ask_model(messages, repair=False):
    """One logical call to the model, with our retry rules. Returns the raw text of the answer."""
    model = os.environ["LLM_MODEL"]
    for attempt in range(1, MAX_ATTEMPTS + 1):
        started = time.time()
        wait = None
        try:
            res = get_client().chat.completions.create(model=model, messages=messages, temperature=0)
        except openai.APITimeoutError:
            if attempt == MAX_ATTEMPTS:
                raise LLMError(504, f"The model did not answer within {TIMEOUT_SECONDS:.0f} seconds.")
        except openai.APIConnectionError:
            if attempt == MAX_ATTEMPTS:
                raise LLMError(502, "Could not reach the model provider.")
        except openai.RateLimitError as e:  # 429: we are going too fast
            if attempt == MAX_ATTEMPTS:
                raise LLMError(503, "The model provider's rate limit was reached. Try again later.")
            wait = retry_after_seconds(e)  # obey Retry-After instead of guessing
        except openai.APIStatusError as e:
            if e.status_code >= 500 and attempt < MAX_ATTEMPTS:
                pass  # provider problem: worth one more try
            else:
                # 400 / 401 / 403 / 404...: retrying would give the same error and waste quota
                log_call(model=model, attempt=attempt, error=f"HTTP {e.status_code}", repair=repair,
                         duration_ms=round((time.time() - started) * 1000))
                raise LLMError(502, f"The model provider refused the request (HTTP {e.status_code}). Not retried.")
        else:
            usage = res.usage
            log_call(
                model=res.model or model,
                attempt=attempt,
                input_tokens=usage.prompt_tokens if usage else None,
                output_tokens=usage.completion_tokens if usage else None,
                duration_ms=round((time.time() - started) * 1000),
                repair=repair,
            )
            return res.choices[0].message.content or ""

        # exponential backoff with jitter: ~1s, then ~2s (+ up to 0.5s random)
        delay = wait if wait is not None else 2 ** (attempt - 1) + random.uniform(0, 0.5)
        log_call(model=model, attempt=attempt, error="retrying", wait_seconds=round(min(delay, 20), 2),
                 repair=repair, duration_ms=round((time.time() - started) * 1000))
        time.sleep(min(delay, 20))
