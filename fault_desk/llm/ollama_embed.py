"""Local text embeddings via Ollama (no cloud tokens)."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Callable

EmbedFn = Callable[[str, str, list[str]], list[list[float]]]


class OllamaEmbedError(Exception):
    """Embedding request failed."""


def embed_texts(
    host: str,
    model: str,
    texts: list[str],
    *,
    timeout_s: float = 120.0,
) -> list[list[float]]:
    if not texts:
        return []
    url = f"{host.rstrip('/')}/api/embed"
    payload = json.dumps({"model": model, "input": texts}).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=payload,
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout_s) as response:
            raw = json.loads(response.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        raise OllamaEmbedError(f"Ollama embed not reachable at {host}: {exc.reason}") from exc
    except json.JSONDecodeError as exc:
        raise OllamaEmbedError("Ollama returned invalid JSON for embed.") from exc

    vectors = raw.get("embeddings")
    if not isinstance(vectors, list) or len(vectors) != len(texts):
        raise OllamaEmbedError("Ollama embed response missing embeddings list.")
    out: list[list[float]] = []
    for index, item in enumerate(vectors):
        if not isinstance(item, list) or not item:
            raise OllamaEmbedError(f"embeddings[{index}] is not a non-empty vector.")
        out.append([float(x) for x in item])
    return out