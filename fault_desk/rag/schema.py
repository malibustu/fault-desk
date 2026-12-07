"""Validate LLM JSON before we show hypotheses to engineers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


class SchemaError(Exception):
    """Model output failed validation."""


_CONFIDENCE = frozenset({"low", "medium", "high"})


@dataclass(frozen=True)
class Hypothesis:
    rank: int
    summary: str
    confidence: str
    supporting: tuple[str, ...]
    contradicting: tuple[str, ...]


@dataclass(frozen=True)
class AskAnswer:
    question: str
    hypotheses: tuple[Hypothesis, ...]
    not_in_evidence: tuple[str, ...]


def parse_ask_answer(raw: dict[str, Any], *, allowed_evidence: frozenset[str]) -> AskAnswer:
    if not isinstance(raw, dict):
        raise SchemaError("Top level must be a JSON object.")
    question = _require_str(raw, "question")
    not_in = _optional_str_list(raw.get("not_in_evidence"))
    hyps_raw = raw.get("hypotheses")
    if not isinstance(hyps_raw, list):
        raise SchemaError("hypotheses must be a list.")
    hypotheses: list[Hypothesis] = []
    for index, item in enumerate(hyps_raw):
        if not isinstance(item, dict):
            raise SchemaError(f"hypotheses[{index}] must be an object.")
        rank = item.get("rank")
        if not isinstance(rank, int) or rank < 1:
            raise SchemaError(f"hypotheses[{index}].rank must be a positive integer.")
        summary = _require_str(item, "summary")
        confidence = item.get("confidence")
        if confidence not in _CONFIDENCE:
            raise SchemaError(f"hypotheses[{index}].confidence must be low|medium|high.")
        supporting = _evidence_list(item.get("supporting"), allowed_evidence, f"hypotheses[{index}].supporting")
        contradicting = _evidence_list(
            item.get("contradicting"),
            allowed_evidence,
            f"hypotheses[{index}].contradicting",
        )
        hypotheses.append(
            Hypothesis(
                rank=rank,
                summary=summary,
                confidence=confidence,
                supporting=supporting,
                contradicting=contradicting,
            )
        )
    hypotheses.sort(key=lambda h: h.rank)
    return AskAnswer(question=question, hypotheses=tuple(hypotheses), not_in_evidence=not_in)


def _require_str(item: dict[str, Any], key: str) -> str:
    value = item.get(key)
    if not isinstance(value, str) or not value.strip():
        raise SchemaError(f"{key} must be a non-empty string.")
    return value.strip()


def _optional_str_list(value: Any) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list):
        raise SchemaError("not_in_evidence must be a list of strings.")
    out: list[str] = []
    for entry in value:
        if not isinstance(entry, str):
            raise SchemaError("not_in_evidence entries must be strings.")
        out.append(entry.strip())
    return tuple(out)


def _evidence_list(value: Any, allowed: frozenset[str], label: str) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list):
        raise SchemaError(f"{label} must be a list.")
    out: list[str] = []
    for entry in value:
        if not isinstance(entry, str):
            raise SchemaError(f"{label} entries must be strings.")
        if entry not in allowed:
            raise SchemaError(f"{label} cites unknown evidence id: {entry}")
        out.append(entry)
    return tuple(out)