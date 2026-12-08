from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fault_desk.archives.store import ArchiveStore
from fault_desk.parsers.index_store import LogEventStore
from fault_desk.tickets.resolve import resolve_ticket_id
from fault_desk.tickets.store import TicketStore

_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "evs_ingest_fail.log"


class Block7Tests(unittest.TestCase):
    def test_desk_ref_assigned_on_create(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "desk.sqlite3"
            store = TicketStore(db, desk_ref_prefix="FD")
            try:
                one = store.create("First")
                two = store.create("Second")
                self.assertRegex(one.desk_ref or "", r"^FD-\d{4}-\d{4}$")
                self.assertRegex(two.desk_ref or "", r"^FD-\d{4}-\d{4}$")
                self.assertNotEqual(one.desk_ref, two.desk_ref)
            finally:
                store.close()

    def test_resolve_hex_or_desk_ref(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "desk.sqlite3"
            store = TicketStore(db, desk_ref_prefix="FD")
            try:
                ticket = store.create("Resolve me")
                assert ticket.desk_ref is not None
                self.assertEqual(resolve_ticket_id(store, ticket.id), ticket.id)
                self.assertEqual(
                    resolve_ticket_id(store, ticket.desk_ref.lower()),
                    ticket.id,
                )
            finally:
                store.close()

    def test_backfill_and_reindex(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db = root / "desk.sqlite3"
            archives_dir = root / "archives"
            tickets = TicketStore(db, desk_ref_prefix="FD")
            archives = ArchiveStore(db, archives_dir)
            log_index = LogEventStore(db)
            try:
                ticket = tickets.create("Reindex")
                record = archives.register_file(
                    ticket.id,
                    _FIXTURE,
                    product_tag="xt_via",
                )
                self.assertEqual(log_index.event_count(str(record.id)), 0)
                summary = log_index.index_archive(record)
                self.assertEqual(summary.event_count, 3)
            finally:
                log_index.close()
                archives.close()
                tickets.close()


if __name__ == "__main__":
    unittest.main()