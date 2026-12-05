import unittest

import app


class TestRepro(unittest.TestCase):
    def test_b01(self):
        self.assertEqual(app.label("zz"), "UNKNOWN")

    def test_b02(self):
        self.assertEqual(app.price("zz"), 0)
