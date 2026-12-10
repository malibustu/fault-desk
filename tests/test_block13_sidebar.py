from __future__ import annotations

import unittest

from fault_desk.web.sidebar import (
    UNCATEGORISED_SLUG,
    slug_to_label,
    slug_to_product_filter,
    tag_to_slug,
)


class Block13SidebarTests(unittest.TestCase):
    def test_tag_slug_round_trip(self) -> None:
        self.assertEqual(tag_to_slug("xt_via"), "xt_via")
        self.assertEqual(slug_to_product_filter("xt_via"), "xt_via")
        self.assertEqual(tag_to_slug(None), UNCATEGORISED_SLUG)
        self.assertEqual(slug_to_product_filter(UNCATEGORISED_SLUG), "__none__")
        self.assertEqual(slug_to_label(UNCATEGORISED_SLUG), "(uncategorised)")


if __name__ == "__main__":
    unittest.main()