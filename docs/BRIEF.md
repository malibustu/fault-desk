# Brief: fault_desk

## Goal
Offline-capable, token-free assistant for engineering and vendors: questions over **manuals + ticket log uploads**, answers as **ranked hypotheses with citations**. Pilot on MacBook; production on VM/dedicated hardware later.

## Boundary (agreed)
- Network OK; must work offline when required (bridge workstation).
- No cloud LLM token spend — Ollama/local models only.
- ~500 PDFs / ~1 GB manuals; logs per ticket.
- EVS MAP family: Live Production, XT-Via, XSquare, IPDirector (tags/parsers over time).
- ServiceNow: INC/sys_id on ticket now; API later.
- General Q&A patterns — not built around one error type.

## Ground rules
Grounding over fluency; deterministic ingest first; validate structured AI output in later blocks; synthetic data in tests.