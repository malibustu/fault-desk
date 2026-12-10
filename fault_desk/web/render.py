"""HTML snippets for chat and ask answers."""

from __future__ import annotations

import html

from fault_desk.asks.library_store import LibraryAskRecord
from fault_desk.asks.store import AskRecord
from fault_desk.rag.evidence import EvidenceChunk
from fault_desk.rag.manual_retrieval import ManualRetrievalHit
from fault_desk.rag.schema import AskAnswer


def render_retrieval_preview(hits: list[ManualRetrievalHit], *, embed_model: str) -> str:
    if not hits:
        return (
            '<section class="evidence-preview"><h2>Evidence preview</h2>'
            '<p class="meta">No manual pages matched. Run '
            "<code>python3 -m fault_desk manual embed-all</code> once if you have not "
            f"built semantic index (<code>{html.escape(embed_model)}</code>), then try "
            "Preview again with a product tag.</p></section>"
        )
    rows: list[str] = []
    for index, hit in enumerate(hits, start=1):
        kinds = ", ".join(html.escape(s) for s in hit.sources)
        link = f"/manuals/read/{html.escape(hit.manual_id)}?page={hit.page_number}"
        rows.append(
            f"<li><span class=\"meta\">#{index} · {kinds}</span> "
            f"<a href=\"{link}\"><strong>{html.escape(hit.title)}</strong></a> "
            f"p.{hit.page_number} — {html.escape(hit.snippet[:160])}</li>"
        )
    return (
        '<section class="evidence-preview"><h2>Evidence preview</h2>'
        '<p class="meta">These pages are sent to Ollama as EVIDENCE (keyword + semantic merge). '
        "Open a link to read the full page before you Ask.</p>"
        f"<ol class=\"evidence-preview-list\">{''.join(rows)}</ol></section>"
    )


def render_library_chat_thread(records: list[LibraryAskRecord]) -> str:
    if not records:
        return (
            '<p class="meta" id="chat">No questions yet — ask about configuration, networking, '
            "or procedures across your imported manuals.</p>"
        )
    blocks: list[str] = ['<div id="chat">', "<h2>Conversation</h2>"]
    for record in records:
        created = record.created_at.strftime("%Y-%m-%d %H:%M UTC")
        scope = (
            f' <span class="meta">· product: {html.escape(record.product_scope)}</span>'
            if record.product_scope
            else ""
        )
        blocks.append(
            f'<div class="chat-turn">'
            f'<p class="chat-q"><strong>You</strong> <span class="meta">{created}</span>{scope}<br>'
            f"{html.escape(record.question)}</p>"
            f'<div class="chat-a"><strong>Desk</strong>'
            f"{_render_answer_html(record.answer, list(record.evidence))}</div></div>"
        )
    blocks.append("</div>")
    return "\n".join(blocks)


def render_chat_thread(records: list[AskRecord], chunks_by_ask: dict[str, list[EvidenceChunk]]) -> str:
    if not records:
        return '<p class="meta" id="chat">No analysis yet — ask a question below to start the conversation.</p>'
    blocks: list[str] = ['<div id="chat">', "<h2>Conversation</h2>"]
    for record in records:
        created = record.created_at.strftime("%Y-%m-%d %H:%M UTC")
        chunks = chunks_by_ask.get(record.id, [])
        blocks.append(
            f'<div class="chat-turn">'
            f'<p class="chat-q"><strong>You</strong> <span class="meta">{created}</span><br>'
            f"{html.escape(record.question)}</p>"
            f'<div class="chat-a"><strong>Desk</strong>'
            f"{_render_answer_html(record.answer, chunks)}</div></div>"
        )
    blocks.append("</div>")
    return "\n".join(blocks)


def _render_answer_html(answer: AskAnswer, chunks: list[EvidenceChunk]) -> str:
    by_id = {c.evidence_id: c for c in chunks}
    parts = ["<ul class='hyp-list'>"]
    for hyp in answer.hypotheses:
        parts.append(
            f"<li class='hypothesis'><strong>#{hyp.rank}</strong> "
            f"({html.escape(hyp.confidence)}) {html.escape(hyp.summary)}"
        )
        cites = []
        for eid in hyp.supporting:
            label = by_id[eid].label if eid in by_id else eid
            cites.append(f"{html.escape(eid)} ({html.escape(label)})")
        if cites:
            parts.append(f"<div class='cite'>+ {'; '.join(cites)}</div>")
        parts.append("</li>")
    parts.append("</ul>")
    if answer.not_in_evidence:
        parts.append("<p class='meta'><strong>Not in evidence:</strong></p><ul>")
        for gap in answer.not_in_evidence:
            parts.append(f"<li>{html.escape(gap)}</li>")
        parts.append("</ul>")
    return "\n".join(parts)