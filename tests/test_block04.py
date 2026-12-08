from __future__ import annotations

import tempfile
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from fault_desk.archives.store import ArchiveStore
from fault_desk.config import DeskConfig
from fault_desk.tickets.models import TicketId
from fault_desk.tickets.store import TicketStore
from fault_desk.vendor.http import _handler_factory


class Block4Tests(unittest.TestCase):
    def test_vendor_token_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "desk.sqlite3"
            store = TicketStore(db)
            try:
                ticket = store.create("Vendor test")
                token = store.ensure_vendor_token(ticket.id)
                self.assertEqual(len(token), 32)
                self.assertEqual(token, store.ensure_vendor_token(ticket.id))
                found = store.get_by_vendor_token(token)
                self.assertIsNotNone(found)
                assert found is not None
                self.assertEqual(found.id, ticket.id)
            finally:
                store.close()

    def test_vendor_http_page(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = DeskConfig(data_root=root)
            db = cfg.db_path
            tickets = TicketStore(db)
            archives = ArchiveStore(db, cfg.archives_dir)
            try:
                ticket = tickets.create("HTTP test", servicenow_inc="INC9")
                token = tickets.ensure_vendor_token(ticket.id)
                sample = root / "x.log"
                sample.write_text("line\n", encoding="utf-8")
                archives.register_file(ticket.id, sample, product_tag="xt_via")
            finally:
                tickets.close()
                archives.close()

            handler = _handler_factory(cfg)
            server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
            port = server.server_address[1]
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                url = f"http://127.0.0.1:{port}/v/{token}/"
                with urllib.request.urlopen(url, timeout=3) as resp:
                    html = resp.read().decode("utf-8")
                self.assertIn("HTTP test", html)
                self.assertIn("x.log", html)
                self.assertIn("Read-only vendor view", html)
            finally:
                server.shutdown()


if __name__ == "__main__":
    unittest.main()