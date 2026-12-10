"""A17: parse -> validate -> repair once -> quarantine. The model's answer is untrusted input."""
import json
from datetime import datetime, timezone
from pathlib import Path

from pydantic import ValidationError

from llm import client as llm
from llm.schema import Enrichment

QUARANTINE = Path(__file__).resolve().parent.parent / "logs" / "quarantine.jsonl"


class EnrichFailed(Exception):
    """The model's answer could not be repaired -> the route returns 422."""


def parse_and_validate(text):
    """Returns (Enrichment, None) if the text is a valid answer, else (None, error message)."""
    cleaned = text.strip()
    if cleaned.startswith("```"):  # remove a ```json ... ``` code fence
        cleaned = cleaned.strip("`")
        cleaned = cleaned[4:] if cleaned.lower().startswith("json") else cleaned
    start, end = cleaned.find("{"), cleaned.rfind("}")  # ignore "Sure! Here's the JSON:" around it
    if start == -1 or end == -1:
        return None, "No JSON object found in the answer."
    try:
        return Enrichment.model_validate_json(cleaned[start:end + 1]), None
    except ValidationError as e:
        return None, str(e)


def quarantine(title, description, raw_output, error):
    QUARANTINE.parent.mkdir(exist_ok=True)
    line = {
        "time": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "prompt_version": llm.PROMPT_VERSION,
        "input": {"title": title, "description": description},
        "raw_output": raw_output,
        "error": error,
    }
    with QUARANTINE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")


def enrich_book(title, description):
    messages = llm.build_messages(title, description)
    text = llm.ask_model(messages)
    result, error = parse_and_validate(text)
    if result:
        return result

    # Repair once, and only once: show the model its own answer and the exact error.
    repair = messages + [
        {"role": "assistant", "content": text},
        {"role": "user", "content": f"Your previous answer was rejected for this reason:\n{error}\n"
                                    "Return only corrected JSON matching the schema."},
    ]
    text2 = llm.ask_model(repair, repair=True)
    result, error2 = parse_and_validate(text2)
    if result:
        return result

    quarantine(title, description, text2, error2)  # give up cleanly, keep the evidence
    raise EnrichFailed(f"The model's answer did not match the schema after one repair: {error2.splitlines()[0]}")
