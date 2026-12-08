import unittest

import app


class TestSibling(unittest.TestCase):
    def test_l1_describe(self):
        self.assertEqual(app.describe("zz"), "unknown: 0")
