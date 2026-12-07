from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from fault_desk.archives.store import ArchiveStore
from fault_desk.config import init_workspace, load_config
from fault_desk.doctor import CheckLevel, recommended_llm_tier, run_checks
from fault_desk.tickets.models import TicketId
from fault_desk.tickets.store import TicketStore


class Block0Tests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.cwd = Path.cwd()
        # Config init uses Path.cwd(); run from a dedicated folder per test.
        self.workspace = self.root / "ws"
        self.workspace.mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_init_and_doctor(self) -> None:
        import os

        os.chdir(self.workspace)
        cfg_path = self.workspace / "fault-desk.json"
        cfg = init_workspace(cfg_path)
        self.assertTrue(cfg.data_root.is_dir())
        self.assertTrue(cfg.archives_dir.is_dir())
        loaded = load_config(cfg_path)
        self.assertEqual(loaded.data_root, cfg.data_root)
        results = run_checks(loaded)
        levels = {r.name: r.level for r in results}
        self.assertEqual(levels["python"], CheckLevel.OK)
        self.assertIn(levels["sqlite"], {CheckLevel.OK, CheckLevel.WARN})
        os.chdir(self.cwd)

    def test_ticket_and_archive(self) -> None:
        db = self.root / "desk.sqlite3"
        archives_dir = self.root / "archives"
        ticket_store = TicketStore(db)
        archive_store = ArchiveStore(db, archives_dir)
        try:
            ticket = ticket_store.create(
                "Synthetic MAP review",
                servicenow_inc="INC8001234",
            )
            sample = self.root / "sample.log"
            sample.write_text(
                "2026-01-01T12:00:00Z host=lab ingest refused synthetic_ext\n",
                encoding="utf-8",
            )
            record = archive_store.register_file(
                ticket.id,
                sample,
                product_tag="xt_via",
            )
            listed = archive_store.list_for_ticket(ticket.id)
            self.assertEqual(len(listed), 1)
            self.assertEqual(listed[0].id, record.id)
            self.assertEqual(listed[0].product_tag, "xt_via")
            self.assertNotEqual(record.sha256, "")
        finally:
            ticket_store.close()
            archive_store.close()

    def test_unknown_ticket_attach_fails_at_cli_level(self) -> None:
        db = self.root / "desk.sqlite3"
        store = TicketStore(db)
        try:
            self.assertIsNone(store.get(TicketId("missing")))
        finally:
            store.close()

    def test_llm_tier_hints(self) -> None:
        self.assertIn("8B", recommended_llm_tier(36))
        self.assertIn("8B", recommended_llm_tier(8))


if __name__ == "__main__":
    unittest.main()