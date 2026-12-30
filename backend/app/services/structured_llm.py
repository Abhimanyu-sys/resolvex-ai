"""Schema-validated LLM calls with an explicit, observable fallback.

Design rule used across ResolveX: the LLM may *propose* structured data, but it
never decides money, policy or approval. Every call here returns either a
validated Pydantic object or None, plus metadata describing what happened, so
callers can fall back to deterministic logic and the trace shows why.
"""
import json
import re
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from app.services import ollama_client

T = TypeVar("T", bound=BaseModel)

_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def _parse(content: str, model_cls: type[T]) -> T:
    cleaned = _FENCE.sub("", content.strip())
    return model_cls.model_validate(json.loads(cleaned))


def structured_call(prompt: str, model_cls: type[T], attempts: int = 2) -> tuple[T | None, dict]:
    """Call the configured provider and validate the answer against model_cls.

    Retries once with a correction hint if the output fails validation.
    """
    meta = {"provider": ollama_client.active_provider(), "attempts": 0, "status": "fallback", "reason": "no_response"}
    current_prompt = prompt
    for attempt in range(1, attempts + 1):
        meta["attempts"] = attempt
        content = ollama_client.raw_completion(current_prompt)
        if content is None:
            meta["reason"] = "provider_unavailable_or_disabled"
            return None, meta
        try:
            parsed = _parse(content, model_cls)
            meta.update(status="ok", reason="validated")
            return parsed, meta
        except (ValueError, ValidationError, json.JSONDecodeError) as exc:
            meta["reason"] = "validation_failed"
            current_prompt = (
                prompt
                + "\n\nYour previous answer was rejected because it did not match the required JSON schema ("
                + str(exc)[:200].replace("\n", " ")
                + "). Return only valid JSON with exactly the required keys."
            )
    return None, meta
