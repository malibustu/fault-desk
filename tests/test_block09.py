from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from fault_desk.asks.store import AskStore
from fault_desk.config import DeskConfig
from fault_desk.manuals.title import derive_manual_title
from fault_desk.products import add_product_tag, normalize_product_tag
from fault_desk.rag.schema import AskAnswer
from fault_desk.tickets.store import TicketStore


class Block9Tests(unittest.TestCase):
    def test_normalize_product_tag(self) -> None:
        self.assertEqual(normalize_product_tag("XT-Via"), "xt_via")

    def test_add_product_persists(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fault-desk.json"
            path.write_text(
                json.dumps({"data_root": str(Path(tmp) / "data"), "product_tags": ["xt_via"]}),
                encoding="utf-8",
            )
            tags = add_product_tag(path, "XStudio")
            self.assertIn("xstudio", tags)
            raw = json.loads(path.read_text())
            self.assertIn("xstudio", raw["product_tags"])

    def test_derive_title_from_filename(self) -> None:
        try:
            import pymupdf
        except ImportError:
            self.skipTest("pymupdf")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "XT-Via_Operations_Guide.pdf"
            doc = pymupdf.open()
            doc.new_page()
            doc.save(str(path))
            doc.close()
            title = derive_manual_title(path)
            self.assertEqual(title, "XT-Via_Operations_Guide")

    def test_ask_chronological_order(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "desk.sqlite3"
            tickets = TicketStore(db)
            asks = AskStore(db)
            try:
                ticket = tickets.create("Chat order")
                asks.save(
                    ticket.id,
                    AskAnswer(question="first", hypotheses=(), not_in_evidence=()),
                )
                asks.save(
                    ticket.id,
                    AskAnswer(question="second", hypotheses=(), not_in_evidence=()),
                )
                rows = asks.list_for_ticket_chronological(ticket.id)
                self.assertEqual([r.question for r in rows], ["first", "second"])
            finally:
                asks.close()
                tickets.close()


if __name__ == "__main__":
    unittest.main()