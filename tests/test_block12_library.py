from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fault_desk.manuals.reader_format import format_page_for_reader
from fault_desk.rag.ask import ask_manual_library
from fault_desk.rag.retrieve import retrieve_manuals
from pathlib import Path

from fault_desk.config import DeskConfig


class Block12LibraryTests(unittest.TestCase):
    def test_reader_detects_heading_and_list(self) -> None:
        text = "NETWORK CONFIGURATION\n\n1.2 Physical ports\n\n- Connect eth0\n- Set VLAN 10"
        html_out = format_page_for_reader(text, None)
        self.assertIn("reader-heading", html_out)
        self.assertIn("reader-list", html_out)

    def test_ask_manual_library_stub(self) -> None:
        try:
            import pymupdf
        except ImportError:
            self.skipTest("pymupdf")

        def stub(_host: str, _model: str, messages: list) -> dict:
            self.assertTrue(messages)
            return {
                "question": "network",
                "hypotheses": [
                    {
                        "rank": 1,
                        "summary": "Stub answer from manual",
                        "confidence": "medium",
                        "supporting": [],
                        "contradicting": [],
                    }
                ],
                "not_in_evidence": ["Need page cites in real run"],
            }

        cfg = DeskConfig(data_root=Path("/tmp"), ollama_model="stub")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdf = root / "g.pdf"
            doc = pymupdf.open()
            page = doc.new_page()
            page.insert_text((72, 72), "network VLAN steps")
            doc.save(str(pdf))
            doc.close()
            from fault_desk.manuals.store import ManualStore

            store = ManualStore(root / "desk.sqlite3", root / "manuals")
            try:
                store.import_pdf(pdf, product_tag="xt_via")
                chunks = retrieve_manuals("network VLAN", store)
                self.assertTrue(chunks)
                eid = chunks[0].evidence_id
                def stub_with_eid(_host: str, _model: str, messages: list) -> dict:
                    return {
                        "question": "network",
                        "hypotheses": [
                            {
                                "rank": 1,
                                "summary": "See manual",
                                "confidence": "medium",
                                "supporting": [eid],
                                "contradicting": [],
                            }
                        ],
                        "not_in_evidence": [],
                    }

                answer, returned = ask_manual_library(
                    cfg,
                    "How is the network configured?",
                    manual_store=store,
                    chat_fn=stub_with_eid,
                )
            finally:
                store.close()
        self.assertEqual(len(answer.hypotheses), 1)
        self.assertTrue(returned)

    def test_retrieve_manuals_respects_product(self) -> None:
        try:
            import pymupdf
        except ImportError:
            self.skipTest("pymupdf")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdf = root / "net.pdf"
            doc = pymupdf.open()
            page = doc.new_page()
            page.insert_text((72, 72), "SYNTHETIC network VLAN configuration steps")
            doc.save(str(pdf))
            doc.close()
            from fault_desk.manuals.store import ManualStore

            store = ManualStore(root / "desk.sqlite3", root / "manuals")
            try:
                manual = store.import_pdf(pdf, product_tag="xt_via")
                scoped = retrieve_manuals("network VLAN", store, product_tag="xt_via")
                other = retrieve_manuals("network VLAN", store, product_tag="live_production")
                self.assertTrue(scoped)
                self.assertFalse(other)
                store.update_product_tag(manual.id, "live_production")
                flipped = retrieve_manuals("network VLAN", store, product_tag="live_production")
                self.assertTrue(flipped)
            finally:
                store.close()


if __name__ == "__main__":
    unittest.main()