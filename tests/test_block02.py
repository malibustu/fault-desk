from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fault_desk.manuals.store import ManualStore


def _write_fixture_pdf(path: Path) -> None:
    import pymupdf

    document = pymupdf.open()
    page = document.new_page()
    page.insert_text(
        (72, 72),
        "SYNTHETIC_CODEC XT-Via ingest reference page.",
    )
    document.save(path)
    document.close()


class Block2Tests(unittest.TestCase):
    def test_import_list_search(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdf = root / "synthetic_manual.pdf"
            _write_fixture_pdf(pdf)
            store = ManualStore(root / "desk.sqlite3", root / "manuals")
            try:
                doc = store.import_pdf(pdf, product_tag="xt_via", title="Synthetic XT")
                self.assertEqual(doc.page_count, 1)
                listed = store.list_documents()
                self.assertEqual(len(listed), 1)
                hits = store.search("SYNTHETIC_CODEC", product_tag="xt_via")
                self.assertGreaterEqual(len(hits), 1)
                self.assertIn("SYNTHETIC_CODEC", hits[0].snippet)
                self.assertEqual(hits[0].page_number, 1)
            finally:
                store.close()


if __name__ == "__main__":
    unittest.main()