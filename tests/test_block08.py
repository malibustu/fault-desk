from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fault_desk.config import DeskConfig
from fault_desk.web.multipart import parse_multipart
from fault_desk.web.router import dispatch


class Block8Tests(unittest.TestCase):
    def test_ticket_list_page(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = DeskConfig(data_root=root)
            response = dispatch(cfg, "GET", "/", "", {}, b"")
            self.assertEqual(response.status.value, 200)
            self.assertIn(b"Fault Desk", response.body)
            self.assertIn(b"Recent tickets", response.body)
            self.assertIn(b"Gordita", response.body)
            self.assertIn(b":root {", response.body)
            self.assertNotIn(b":root {{", response.body)

    def test_multipart_field(self) -> None:
        body = (
            b"--b\r\n"
            b'Content-Disposition: form-data; name="title"\r\n\r\n'
            b"Hello\r\n"
            b"--b--\r\n"
        )
        fields, files = parse_multipart(body, "multipart/form-data; boundary=b")
        self.assertEqual(fields.get("title"), "Hello")
        self.assertEqual(files, {})

    def test_admin_open_without_secret(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = DeskConfig(data_root=Path(tmp))
            response = dispatch(cfg, "GET", "/admin", "", {}, b"")
            self.assertEqual(response.status.value, 200)
            self.assertIn(b"doctor", response.body.lower())


if __name__ == "__main__":
    unittest.main()