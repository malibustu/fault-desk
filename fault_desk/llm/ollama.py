"""Local chat completion via Ollama — no cloud tokens."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any, Callable


class OllamaError(Exception):
    """Ollama request failed."""


ChatFn = Callable[[list[dict[str, str]], str], str]


def chat_json(
    host: str,
    model: str,
    messages: list[dict[str, str]],
    *,
    timeout_s: float = 120.0,
) -> dict[str, Any]:
    url = f"{host.rstrip('/')}/api/chat"
    payload = {
        "model": model,
        "messages": messages,
        "stream": False,
        "format": "json",
    }
    body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout_s) as response:
            raw = json.loads(response.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        raise OllamaError(f"Ollama not reachable at {host}: {exc.reason}") from exc
    except json.JSONDecodeError as exc:
        raise OllamaError("Ollama returned invalid JSON envelope.") from exc

    message = raw.get("message")
    if not isinstance(message, dict):
        raise OllamaError("Ollama response missing message object.")
    content = message.get("content")
    if not isinstance(content, str):
        raise OllamaError("Ollama message missing content string.")
    try:
        parsed = json.loads(content)
    except json.JSONDecodeError as exc:
        raise OllamaError("Model content is not valid JSON.") from exc
    if not isinstance(parsed, dict):
        raise OllamaError("Model JSON must be an object.")
    return parsed