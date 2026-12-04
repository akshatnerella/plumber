import unittest

import app


class TestDecoys(unittest.TestCase):
    def test_d1(self):
        with self.assertRaises(ValueError):
            app.parse_qty("-1")
