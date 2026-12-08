from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fault_desk.asks.store import AskStore
from fault_desk.config import DeskConfig
from fault_desk.rag.schema import AskAnswer, Hypothesis
from fault_desk.servicenow_work_note import format_work_note
from fault_desk.tickets.models import Ticket, TicketId, TicketStatus
from fault_desk.tickets.store import TicketStore


class Block5Tests(unittest.TestCase):
    def test_work_note_contains_inc_and_hypothesis(self) -> None:
        ticket = Ticket(
            id=TicketId("abc"),
            title="Test",
            status=TicketStatus.OPEN,
            created_at=__import__("datetime").datetime.now(__import__("datetime").timezone.utc),
            servicenow_inc="INC9000",
            servicenow_sys_id="sys123",
        )
        answer = AskAnswer(
            question="why fail",
            hypotheses=(
                Hypothesis(
                    rank=1,
                    summary="Ingest path rejected type",
                    confidence="medium",
                    supporting=("log:x:L1",),
                    contradicting=(),
                ),
            ),
            not_in_evidence=("root cause not confirmed",),
        )
        cfg = DeskConfig(
            data_root=Path("/tmp"),
            servicenow_inc_url_template="https://sn.example/{sys_id}",
        )
        text = format_work_note(ticket, answer, cfg)
        self.assertIn("INC9000", text)
        self.assertIn("Ingest path rejected", text)
        self.assertIn("log:x:L1", text)
        self.assertIn("https://sn.example/sys123", text)

    def test_ask_store_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "desk.sqlite3"
            tickets = TicketStore(db)
            asks = AskStore(db)
            try:
                ticket = tickets.create("Save ask", servicenow_inc="INC1")
                answer = AskAnswer(
                    question="q",
                    hypotheses=(),
                    not_in_evidence=(),
                )
                saved = asks.save(ticket.id, answer)
                listed = asks.list_for_ticket(ticket.id)
                self.assertEqual(len(listed), 1)
                self.assertEqual(listed[0].id, saved.id)
            finally:
                tickets.close()
                asks.close()


if __name__ == "__main__":
    unittest.main()