"""Local chat completion via Ollama — no cloud tokens."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any


class OllamaError(Exception):
    """Ollama request failed."""


def list_model_names(host: str, *, timeout_s: float = 5.0) -> list[str]:
    url = f"{host.rstrip('/')}/api/tags"
    request = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=timeout_s) as response:
            raw = json.loads(response.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        raise OllamaError(f"Cannot list models at {host}: {exc.reason}") from exc
    models = raw.get("models")
    if not isinstance(models, list):
        return []
    names: list[str] = []
    for entry in models:
        if isinstance(entry, dict) and isinstance(entry.get("name"), str):
            names.append(entry["name"])
    return names


def chat_json(
    host: str,
    model: str,
    messages: list[dict[str, str]],
    *,
    timeout_s: float = 300.0,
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
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:400]
        if exc.code == 404:
            available = ", ".join(list_model_names(host)[:8]) or "(none listed)"
            raise OllamaError(
                f"Model {model!r} not found in Ollama (HTTP 404). "
                f"Set ollama_model in fault-desk.json to one of: {available}"
            ) from exc
        raise OllamaError(f"Ollama HTTP {exc.code}: {detail}") from exc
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