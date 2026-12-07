"""Prompt templates — evidence-only answers."""

from __future__ import annotations

from fault_desk.rag.evidence import EvidenceChunk

_SYSTEM = """You are a broadcast engineering assistant. Answer ONLY using the EVIDENCE blocks.
Output a single JSON object with keys: question, hypotheses, not_in_evidence.
Each hypothesis: rank (int from 1), summary (string), confidence (low|medium|high),
supporting (list of evidence_id strings), contradicting (list of evidence_id strings).
Every factual claim in a summary must have at least one id in supporting.
If evidence is insufficient, use fewer hypotheses and list gaps in not_in_evidence.
Do not invent evidence ids. Do not cite ids not present in EVIDENCE."""


def build_messages(question: str, chunks: list[EvidenceChunk]) -> list[dict[str, str]]:
    evidence_block = _format_evidence(chunks)
    user = (
        f"QUESTION:\n{question.strip()}\n\n"
        f"EVIDENCE:\n{evidence_block}\n\n"
        "Respond with JSON only."
    )
    return [
        {"role": "system", "content": _SYSTEM},
        {"role": "user", "content": user},
    ]


def _format_evidence(chunks: list[EvidenceChunk]) -> str:
    if not chunks:
        return "(no evidence retrieved — say so in not_in_evidence)"
    parts: list[str] = []
    for chunk in chunks:
        parts.append(
            f"---\nevidence_id: {chunk.evidence_id}\n"
            f"source: {chunk.source}\n"
            f"label: {chunk.label}\n"
            f"text:\n{chunk.excerpt}\n"
        )
    return "".join(parts)