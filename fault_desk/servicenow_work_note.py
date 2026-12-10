"""Plain-text work note for pasting into ServiceNow — no API."""

from __future__ import annotations

from fault_desk.config import DeskConfig
from fault_desk.rag.schema import AskAnswer
from fault_desk.servicenow import incident_url
from fault_desk.tickets.models import Ticket


def format_work_note(ticket: Ticket, answer: AskAnswer, cfg: DeskConfig) -> str:
    lines = [
        "fault_desk analysis (paste into ServiceNow work note)",
        "---",
    ]
    if ticket.servicenow_inc:
        lines.append(f"INC: {ticket.servicenow_inc}")
    sn_url = incident_url(cfg.servicenow_inc_url_template, ticket.servicenow_sys_id or "")
    if sn_url:
        lines.append(f"Incident link: {sn_url}")
    if ticket.desk_ref:
        lines.append(f"Desk reference: {ticket.desk_ref}")
    lines.append(f"Desk ticket id: {ticket.id}")
    lines.append("")
    lines.append(f"Question: {answer.question}")
    lines.append("")
    if answer.hypotheses:
        lines.append("Hypotheses (ranked, not signed off):")
        for hyp in answer.hypotheses:
            lines.append(f"{hyp.rank}. [{hyp.confidence}] {hyp.summary}")
            if hyp.supporting:
                lines.append(f"   Citations: {', '.join(hyp.supporting)}")
            if hyp.contradicting:
                lines.append(f"   Contradicting: {', '.join(hyp.contradicting)}")
        lines.append("")
    else:
        lines.append("Hypotheses: (none returned)")
        lines.append("")
    if answer.not_in_evidence:
        lines.append("Not in evidence:")
        for gap in answer.not_in_evidence:
            lines.append(f"  - {gap}")
        lines.append("")
    lines.append("---")
    lines.append("Generated locally by fault_desk. Engineer sign-off required.")
    return "\n".join(lines)