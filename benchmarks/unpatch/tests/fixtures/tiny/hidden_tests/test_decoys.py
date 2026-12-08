import unittest

import app


class TestDecoys(unittest.TestCase):
    def test_d1(self):
        with self.assertRaises(ValueError):
            app.parse_qty("-1")

    def test_d2(self):
        with self.assertRaisesRegex(ValueError, "quantity required"):
            app.parse_qty(None)
