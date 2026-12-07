from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from fault_desk.archives.store import ArchiveStore
from fault_desk.config import DeskConfig
from fault_desk.manuals.store import ManualStore
from fault_desk.rag.ask import ask_ticket
from fault_desk.rag.retrieve import retrieve_for_ticket
from fault_desk.tickets.models import TicketId
from fault_desk.rag.schema import SchemaError, parse_ask_answer
from fault_desk.tickets.store import TicketStore


def _write_fixture_pdf(path: Path) -> None:
    import pymupdf

    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "SYNTHETIC_CODEC XT-Via operator guide.")
    document.save(path)
    document.close()


class Block3Tests(unittest.TestCase):
    def test_schema_rejects_unknown_citation(self) -> None:
        allowed = frozenset({"manual:abc:p1"})
        raw = {
            "question": "q",
            "hypotheses": [
                {
                    "rank": 1,
                    "summary": "guess",
                    "confidence": "low",
                    "supporting": ["log:missing:L1"],
                    "contradicting": [],
                }
            ],
            "not_in_evidence": [],
        }
        with self.assertRaises(SchemaError):
            parse_ask_answer(raw, allowed_evidence=allowed)

    def test_retrieve_manual_and_log(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db = root / "desk.sqlite3"
            manuals_dir = root / "manuals"
            archives_dir = root / "archives"
            pdf = root / "guide.pdf"
            _write_fixture_pdf(pdf)
            tickets = TicketStore(db)
            archives = ArchiveStore(db, archives_dir)
            manuals = ManualStore(db, manuals_dir)
            try:
                ticket = tickets.create("RAG test")
                log = root / "run.log"
                log.write_text("job 12345 SYNTHETIC_CODEC failure line\n", encoding="utf-8")
                archives.register_file(ticket.id, log, product_tag="xt_via")
                manuals.import_pdf(pdf, product_tag="xt_via", title="Guide")
                chunks = retrieve_for_ticket(
                    "SYNTHETIC_CODEC job 12345",
                    ticket.id,
                    manual_store=manuals,
                    archive_store=archives,
                )
                sources = {c.source for c in chunks}
                self.assertIn("manual", sources)
                self.assertIn("log", sources)
            finally:
                tickets.close()
                archives.close()
                manuals.close()

    def test_ask_with_stub_llm(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db = root / "desk.sqlite3"
            manuals_dir = root / "manuals"
            archives_dir = root / "archives"
            tickets = TicketStore(db)
            archives = ArchiveStore(db, archives_dir)
            manuals = ManualStore(db, manuals_dir)
            try:
                ticket = tickets.create("Ask test")
                log = root / "evt.log"
                log.write_text("error SYNTHETIC_CODEC on line 9\n", encoding="utf-8")
                archives.register_file(ticket.id, log)
                question = "SYNTHETIC_CODEC error"
                preview = retrieve_for_ticket(
                    question,
                    TicketId(ticket.id),
                    manual_store=manuals,
                    archive_store=archives,
                )
                self.assertGreater(len(preview), 0)
                cite = preview[0].evidence_id
                cfg = DeskConfig(
                    data_root=root,
                    ollama_host="http://127.0.0.1:11434",
                    ollama_model="stub",
                )

                def stub_chat(_host: str, _model: str, _messages: list) -> dict:
                    return {
                        "question": question,
                        "hypotheses": [
                            {
                                "rank": 1,
                                "summary": "SYNTHETIC_CODEC mentioned in log",
                                "confidence": "medium",
                                "supporting": [cite],
                                "contradicting": [],
                            }
                        ],
                        "not_in_evidence": [],
                    }

                answer, _chunks = ask_ticket(
                    cfg,
                    ticket.id,
                    question,
                    manual_store=manuals,
                    archive_store=archives,
                    chat_fn=stub_chat,
                )
                self.assertEqual(answer.hypotheses[0].supporting[0], cite)
            finally:
                tickets.close()
                archives.close()
                manuals.close()


if __name__ == "__main__":
    unittest.main()