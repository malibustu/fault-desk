"""Route chat completion to Ollama (default) or Gemini."""

from __future__ import annotations

from typing import Any

from fault_desk.config import DeskConfig
from fault_desk.llm.gemini import GeminiError, chat_json as gemini_chat_json
from fault_desk.llm.ollama import OllamaError, chat_json as ollama_chat_json


class LlmError(Exception):
    """Configured LLM provider failed."""


def chat_json(cfg: DeskConfig, messages: list[dict[str, str]]) -> dict[str, Any]:
    provider = (cfg.llm_provider or "ollama").strip().lower()
    if provider == "gemini":
        try:
            return gemini_chat_json(cfg.gemini_model, messages)
        except GeminiError as exc:
            raise LlmError(str(exc)) from exc
    try:
        return ollama_chat_json(cfg.ollama_host, cfg.ollama_model, messages)
    except OllamaError as exc:
        raise LlmError(str(exc)) from exc


def provider_label(cfg: DeskConfig) -> str:
    provider = (cfg.llm_provider or "ollama").strip().lower()
    if provider == "gemini":
        return f"Gemini ({cfg.gemini_model})"
    return f"Ollama ({cfg.ollama_model})"