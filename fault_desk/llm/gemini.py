"""Google Gemini chat — optional when GEMINI_API_KEY is set (manual library ask)."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

_GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"


class GeminiError(Exception):
    """Gemini request failed."""


def api_key_from_env() -> str:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise GeminiError(
            "GEMINI_API_KEY is not set. Export it in your shell or use llm_provider=ollama."
        )
    return key


def chat_json(
    model: str,
    messages: list[dict[str, str]],
    *,
    api_key: str | None = None,
    timeout_s: float = 300.0,
) -> dict[str, Any]:
    key = (api_key or api_key_from_env()).strip()
    system_parts: list[str] = []
    contents: list[dict[str, Any]] = []
    for message in messages:
        role = message.get("role", "user")
        text = message.get("content", "")
        if role == "system":
            system_parts.append(text)
            continue
        gemini_role = "model" if role == "assistant" else "user"
        contents.append({"role": gemini_role, "parts": [{"text": text}]})
    if not contents:
        raise GeminiError("No user/assistant messages to send.")
    model_path = urllib.parse.quote(model, safe="")
    url = f"{_GEMINI_BASE}/models/{model_path}:generateContent"
    payload: dict[str, Any] = {
        "contents": contents,
        "generationConfig": {
            "responseMimeType": "application/json",
            "temperature": 0.2,
        },
    }
    if system_parts:
        payload["systemInstruction"] = {"parts": [{"text": "\n\n".join(system_parts)}]}
    body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        f"{url}?key={key}",
        data=body,
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout_s) as response:
            raw = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        raise GeminiError(f"Gemini HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise GeminiError(f"Gemini not reachable: {exc.reason}") from exc
    except json.JSONDecodeError as exc:
        raise GeminiError("Gemini returned invalid JSON envelope.") from exc

    candidates = raw.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        raise GeminiError("Gemini returned no candidates.")
    parts = candidates[0].get("content", {}).get("parts")
    if not isinstance(parts, list) or not parts:
        raise GeminiError("Gemini candidate missing content parts.")
    text = parts[0].get("text")
    if not isinstance(text, str):
        raise GeminiError("Gemini part missing text.")
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise GeminiError("Gemini content is not valid JSON.") from exc
    if not isinstance(parsed, dict):
        raise GeminiError("Gemini JSON must be an object.")
    return parsed