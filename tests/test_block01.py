from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fault_desk.archives.store import ArchiveStore
from fault_desk.config import DeskConfig
from fault_desk.servicenow import incident_url
from fault_desk.tickets.display import format_ticket_list_row, format_ticket_show
from fault_desk.tickets.store import TicketStore


class Block1Tests(unittest.TestCase):
    def test_incident_url_requires_sys_id(self) -> None:
        tpl = "https://sn.example/nav?sys_id={sys_id}"
        self.assertIsNone(incident_url(tpl, None))
        self.assertEqual(incident_url(tpl, "abc"), "https://sn.example/nav?sys_id=abc")

    def test_list_and_show_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db = root / "desk.sqlite3"
            archives_dir = root / "archives"
            tickets = TicketStore(db)
            archives = ArchiveStore(db, archives_dir)
            try:
                one = tickets.create(
                    "First",
                    servicenow_inc="INC001",
                    servicenow_sys_id="sys111",
                )
                two = tickets.create("Second")
                sample = root / "a.log"
                sample.write_text("line\n", encoding="utf-8")
                archives.register_file(one.id, sample, product_tag="xt_via")
                listed = tickets.list_all()
                self.assertEqual(len(listed), 2)
                self.assertEqual(listed[0].id, two.id)
                row = format_ticket_list_row(one)
                self.assertIn("INC001", row)
                cfg = DeskConfig(
                    data_root=root,
                    servicenow_inc_url_template="https://sn.example/{sys_id}",
                )
                text = format_ticket_show(one, archives.list_for_ticket(one.id), cfg)
                self.assertIn("servicenow_url: https://sn.example/sys111", text)
                self.assertIn("archives: 1", text)
                self.assertIn("xt_via", text)
            finally:
                tickets.close()
                archives.close()


if __name__ == "__main__":
    unittest.main()