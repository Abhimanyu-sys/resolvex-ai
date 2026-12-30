import json
from urllib.error import URLError

from pydantic import BaseModel

from app.core.config import settings
from app.services import ollama_client, structured_llm


class Tiny(BaseModel):
    value: int


def _patch(monkeypatch, outputs):
    calls = {"n": 0, "prompts": []}

    def fake(prompt, max_output_tokens=700):
        calls["prompts"].append(prompt)
        item = outputs[min(calls["n"], len(outputs) - 1)]
        calls["n"] += 1
        return item

    monkeypatch.setattr(ollama_client, "raw_completion", fake)
    return calls


def test_valid_json_is_returned(monkeypatch):
    _patch(monkeypatch, ['{"value": 3}'])
    result, meta = structured_llm.structured_call("p", Tiny)
    assert result.value == 3 and meta["status"] == "ok"


def test_markdown_fenced_json_is_accepted(monkeypatch):
    _patch(monkeypatch, ['```json\n{"value": 4}\n```'])
    result, _ = structured_llm.structured_call("p", Tiny)
    assert result.value == 4


def test_invalid_then_valid_retries_once_with_correction_hint(monkeypatch):
    calls = _patch(monkeypatch, ["nonsense", '{"value": 9}'])
    result, meta = structured_llm.structured_call("p", Tiny)
    assert result.value == 9 and meta["attempts"] == 2
    assert "rejected" in calls["prompts"][1]


def test_persistent_invalid_output_returns_none(monkeypatch):
    _patch(monkeypatch, ['{"value": "x"}'])
    result, meta = structured_llm.structured_call("p", Tiny)
    assert result is None and meta["status"] == "fallback" and meta["reason"] == "validation_failed"


def test_disabled_provider_returns_none_without_error():
    result, meta = structured_llm.structured_call("p", Tiny)
    assert result is None and meta["reason"] == "provider_unavailable_or_disabled"


def test_network_failure_never_raises(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "gemini")
    monkeypatch.setattr(settings, "gemini_api_key", "k")

    def boom(*args, **kwargs):
        raise URLError("down")

    monkeypatch.setattr(ollama_client, "urlopen", boom)
    assert ollama_client.raw_completion("p") is None
    result, meta = structured_llm.structured_call("p", Tiny)
    assert result is None and meta["status"] == "fallback"


def test_gemini_raw_completion_parses_provider_envelope(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "gemini")
    monkeypatch.setattr(settings, "gemini_api_key", "k")

    class Resp:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return json.dumps({"candidates": [{"content": {"parts": [{"text": '{"value": 1}'}]}}]}).encode()

    monkeypatch.setattr(ollama_client, "urlopen", lambda *a, **k: Resp())
    result, meta = structured_llm.structured_call("p", Tiny)
    assert result.value == 1 and meta["provider"] == "gemini"
