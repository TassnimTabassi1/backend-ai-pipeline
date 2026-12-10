"""A17: the input and output shapes of POST /enrich, written BEFORE any model call."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# The closed list: anything else from the model is a validation failure, not a new category.
Category = Literal["fiction", "non_fiction", "poetry", "children", "other"]


class EnrichInput(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    description: str = Field(min_length=1, max_length=2000)


class Enrichment(BaseModel):
    model_config = ConfigDict(extra="forbid")  # the model may not add fields

    category: Category
    summary: str = Field(min_length=1, max_length=200)
    confidence: float = Field(ge=0.0, le=1.0)
    needs_review: bool


# Stub mode (LLM_STUB=1): a fixed answer that satisfies the schema, with zero model calls.
STUB = Enrichment(
    category="fiction",
    summary="Stub answer: no model was called.",
    confidence=1.0,
    needs_review=False,
)


# Kill switch (LLM_ENABLED=false): a safe, deterministic answer that tells a human to look.
FALLBACK = Enrichment(
    category="other",
    summary="AI enrichment is turned off: this book needs a human review.",
    confidence=0.0,
    needs_review=True,
)
