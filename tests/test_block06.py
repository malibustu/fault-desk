from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fault_desk.archives.store import ArchiveStore
from fault_desk.parsers.evs_map import EvsMapLogParser
from fault_desk.parsers.index_store import LogEventStore
from fault_desk.parsers.registry import parse_archive_file
from fault_desk.rag.retrieve import retrieve_for_ticket
from fault_desk.tickets.store import TicketStore


_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "evs_ingest_fail.log"


class Block6Tests(unittest.TestCase):
    def test_evs_map_extracts_job_and_stage(self) -> None:
        parser = EvsMapLogParser()
        events = parser.parse_text_file(_FIXTURE)
        self.assertGreaterEqual(len(events), 3)
        fail = next(e for e in events if e.line_number == 2)
        self.assertEqual(fail.job_id, "424242")
        self.assertEqual(fail.stage, "ingest")
        self.assertEqual(fail.severity, "failure")

    def test_index_and_retrieve_ingest_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db = root / "desk.sqlite3"
            archives_dir = root / "archives"
            tickets = TicketStore(db)
            archives = ArchiveStore(db, archives_dir)
            log_index = LogEventStore(db)
            try:
                ticket = tickets.create("Parser test")
                record = archives.register_file(
                    ticket.id,
                    _FIXTURE,
                    product_tag="xt_via",
                )
                summary = log_index.index_archive(record)
                self.assertEqual(summary.parser_name, "evs_map")
                self.assertEqual(summary.event_count, 3)

                hits = log_index.search_archives(
                    "ingest failure",
                    [record],
                    limit=5,
                )
                self.assertTrue(hits)
                self.assertIn("ingest", hits[0].excerpt.lower())

                chunks = retrieve_for_ticket(
                    "job 424242 codec",
                    ticket.id,
                    manual_store=_NullManuals(),
                    archive_store=archives,
                    log_event_store=log_index,
                )
                self.assertTrue(any(c.source == "log" for c in chunks))
            finally:
                log_index.close()
                archives.close()
                tickets.close()

    def test_generic_parser_when_no_product_tag(self) -> None:
        events, summary = parse_archive_file(_FIXTURE, product_tag=None)
        self.assertEqual(summary.parser_name, "generic")
        self.assertEqual(summary.event_count, 3)


class _NullManuals:
    def search(self, *args, **kwargs):
        return []

    def page_excerpt(self, *args, **kwargs):
        return None


if __name__ == "__main__":
    unittest.main()