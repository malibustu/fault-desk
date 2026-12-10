from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fault_desk.manuals.reader_format import format_page_for_reader
from fault_desk.manuals.store import ManualStore, _fts_query


class Block11ManualsTests(unittest.TestCase):
    def test_fts_query_avoids_dot_syntax_errors(self) -> None:
        built = _fts_query("How does v2.0 networking work?")
        self.assertNotIn("v2.0", built)
        self.assertIn('"v2"', built)

    def test_reader_formats_paragraphs_and_highlight(self) -> None:
        text = "Codec failure\n\nSecond paragraph ingest."
        html_out = format_page_for_reader(text, "ingest")
        self.assertIn("<p>", html_out)
        self.assertIn("<mark>ingest</mark>", html_out.lower())

    def test_update_product_tag_reindexes_fts(self) -> None:
        try:
            import pymupdf
        except ImportError:
            self.skipTest("pymupdf")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdf = root / "doc.pdf"
            doc = pymupdf.open()
            page = doc.new_page()
            page.insert_text((72, 72), "SYNTHETIC ingest keyword")
            doc.save(str(pdf))
            doc.close()
            store = ManualStore(root / "desk.sqlite3", root / "manuals")
            try:
                manual = store.import_pdf(pdf, product_tag="xt_via")
                hits = store.search_in_manual(manual.id, "ingest")
                self.assertTrue(hits)
                updated = store.update_product_tag(manual.id, "live_production")
                assert updated is not None
                self.assertEqual(updated.product_tag, "live_production")
                scoped = store.search("ingest", product_tag="live_production")
                self.assertTrue(any(h.manual_id == manual.id for h in scoped))
            finally:
                store.close()


if __name__ == "__main__":
    unittest.main()