from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fault_desk.manuals.bulk_import import collect_pdf_paths, import_pdf_paths
from fault_desk.manuals.store import ManualStore
from fault_desk.web.multipart import file_parts, parse_multipart


class Block10BulkTests(unittest.TestCase):
    def test_multipart_multiple_pdf_parts(self) -> None:
        body = (
            b"--b\r\n"
            b'Content-Disposition: form-data; name="pdf"; filename="a.pdf"\r\n\r\n'
            b"a\r\n"
            b"--b\r\n"
            b'Content-Disposition: form-data; name="pdf"; filename="b.pdf"\r\n\r\n'
            b"b\r\n"
            b"--b--\r\n"
        )
        _, files = parse_multipart(body, "multipart/form-data; boundary=b")
        parts = file_parts(files, "pdf")
        self.assertEqual(len(parts), 2)
        self.assertEqual(parts[0][0], "a.pdf")

    def test_import_dir_collect(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "one.pdf").write_bytes(b"x")
            (root / "two.PDF").write_bytes(b"y")
            (root / "skip.txt").write_text("n", encoding="utf-8")
            paths = collect_pdf_paths(root, recursive=False)
            self.assertEqual(len(paths), 2)

    def test_bulk_import_skips_bad_pdf(self) -> None:
        try:
            import pymupdf
        except ImportError:
            self.skipTest("pymupdf")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db = root / "desk.sqlite3"
            good = root / "good.pdf"
            bad = root / "bad.pdf"
            bad.write_bytes(b"not a pdf")
            doc = pymupdf.open()
            doc.new_page()
            doc.save(str(good))
            doc.close()
            store = ManualStore(db, root / "manuals")
            try:
                report = import_pdf_paths(store, [good, bad], product_tag="xt_via")
                self.assertEqual(report.ok_count, 1)
                self.assertEqual(report.fail_count, 1)
            finally:
                store.close()


if __name__ == "__main__":
    unittest.main()