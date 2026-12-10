"""A17: everything that talks to the LLM lives here."""
import json
import os
from pathlib import Path

from openai import OpenAI

PROMPT_VERSION = "enrich-v1"
PROMPT = (Path(__file__).resolve().parent.parent / "prompts" / f"{PROMPT_VERSION}.md").read_text(encoding="utf-8")


def get_client():
    return OpenAI(base_url=os.environ["LLM_BASE_URL"], api_key=os.environ["LLM_API_KEY"])


def build_messages(title, description):
    # The instructions go in the system message. The book (untrusted data) goes in a
    # separate user message, JSON-encoded so it cannot break out of its quotes.
    book = json.dumps({"title": title, "description": description}, ensure_ascii=False)
    return [
        {"role": "system", "content": PROMPT},
        {"role": "user", "content": f"Book: {book}"},
    ]


def ask_model(messages):
    """One call to the model. Returns its raw text."""
    res = get_client().chat.completions.create(
        model=os.environ["LLM_MODEL"],
        messages=messages,
        temperature=0,  # same input -> same answer, no creativity
    )
    return res.choices[0].message.content or ""
