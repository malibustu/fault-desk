from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fault_desk.config import DeskConfig
from fault_desk.manuals.embed_index import (
    _pack_vector,
    ensure_embedding_schema,
    index_manual,
    vector_search,
)
from fault_desk.manuals.models import ManualSearchHit
from fault_desk.manuals.store import ManualStore
from fault_desk.rag.manual_retrieval import _merge_hits, plan_manual_retrieval


class Block14EmbeddingsTests(unittest.TestCase):
    def test_merge_rrf_boosts_pages_in_both_lists(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store = ManualStore(root / "d.sqlite3", root / "manuals")
            try:
                shared = ManualSearchHit(
                    manual_id="a",
                    title="Guide",
                    product_tag="xt_via",
                    page_number=2,
                    snippet="upgrade installer",
                )
                fts = [shared]
                vector = [shared]
                merged = _merge_hits(fts, vector, store)
                self.assertEqual(len(merged), 1)
                self.assertEqual(merged[0].page_number, 2)
                self.assertEqual(set(merged[0].sources), {"keyword", "semantic"})
            finally:
                store.close()

    def test_plan_manual_retrieval_offline_uses_fts_only(self) -> None:
        try:
            import pymupdf
        except ImportError:
            self.skipTest("pymupdf")

        cfg = DeskConfig(data_root=Path("/tmp"), offline=True)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db = root / "desk.sqlite3"
            manuals_dir = root / "manuals"
            pdf = root / "g.pdf"
            doc = pymupdf.open()
            page = doc.new_page()
            page.insert_text((72, 72), "upgrade installer light release")
            doc.save(pdf)
            doc.close()
            store = ManualStore(db, manuals_dir)
            try:
                manual = store.import_pdf(pdf, product_tag="xsquare")
                hits = plan_manual_retrieval(
                    "upgrade to v4.16",
                    store,
                    cfg=cfg,
                    product_tag="xsquare",
                )
                self.assertTrue(hits)
                self.assertTrue(any("keyword" in h.sources for h in hits))
                self.assertFalse(any("semantic" in h.sources for h in hits))
                self.assertEqual(manual.id, hits[0].manual_id)
            finally:
                store.close()

    def test_vector_search_with_stub_embeddings(self) -> None:
        try:
            import pymupdf
        except ImportError:
            self.skipTest("pymupdf")

        def stub(_host: str, _model: str, texts: list[str]) -> list[list[float]]:
            out: list[list[float]] = []
            for text in texts:
                if "installer" in text.lower():
                    out.append([1.0, 0.0, 0.0])
                else:
                    out.append([0.0, 1.0, 0.0])
            return out

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db = root / "desk.sqlite3"
            manuals_dir = root / "manuals"
            pdf = root / "g.pdf"
            doc = pymupdf.open()
            p1 = doc.new_page()
            p1.insert_text((72, 72), "upgrade overview")
            p2 = doc.new_page()
            p2.insert_text((72, 72), "run the installer package")
            doc.save(pdf)
            doc.close()
            store = ManualStore(db, manuals_dir)
            try:
                manual = store.import_pdf(pdf, product_tag="xsquare")
                indexed = index_manual(
                    store,
                    manual.id,
                    host="http://127.0.0.1:9",
                    model="stub-model",
                    embed_fn=stub,
                )
                self.assertEqual(indexed, 2)
                ensure_embedding_schema(store._conn)  # noqa: SLF001
                hits = vector_search(
                    store,
                    [1.0, 0.0, 0.0],
                    model="stub-model",
                    limit=3,
                )
                self.assertTrue(hits)
                self.assertEqual(hits[0].page_number, 2)
            finally:
                store.close()

    def test_embedding_stats_reads_sqlite_row(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store = ManualStore(root / "d.sqlite3", root / "manuals")
            try:
                ensure_embedding_schema(store._conn)  # noqa: SLF001
                store._conn.execute(  # noqa: SLF001
                    """
                    INSERT INTO manual_page_embeddings
                    (manual_id, page_number, title, product_tag, model, dims, vector)
                    VALUES ('m1', 1, 'T', 'p', 'stub-model', 1, ?)
                    """,
                    (_pack_vector([1.0]),),
                )
                store._conn.commit()  # noqa: SLF001
                pages, manuals = store.embedding_index_stats()
                self.assertEqual(pages, 1)
                self.assertEqual(manuals, 1)
            finally:
                store.close()


if __name__ == "__main__":
    unittest.main()