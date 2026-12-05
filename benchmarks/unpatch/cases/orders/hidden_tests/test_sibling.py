import unittest
from decimal import Decimal

from hidden_tests.support import catalog, repo_with_deleted_order
from shop import reports
from shop.errors import OrderNotFound


class TestSibling(unittest.TestCase):
    def test_l1_monthly_export(self):
        with self.assertRaises(OrderNotFound):
            reports.monthly_export(repo_with_deleted_order(), [1, 2])

    def test_l2_inventory_value(self):
        self.assertEqual(reports.inventory_value(catalog()), Decimal("569.95"))
