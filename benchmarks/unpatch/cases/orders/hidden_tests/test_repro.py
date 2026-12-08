import unittest
from decimal import Decimal

from hidden_tests.support import catalog, repo_with_deleted_order
from shop import orders, pricing
from shop.api import handle_create_order
from shop.errors import OrderNotFound
from shop.repository import OrderRepository


class TestRepro(unittest.TestCase):
    def test_b01(self):
        with self.assertRaises(OrderNotFound):
            orders.invoice(repo_with_deleted_order(), 2)

    def test_b02(self):
        with self.assertRaises(OrderNotFound):
            orders.receipt_email(repo_with_deleted_order(), 2)

    def test_b03(self):
        with self.assertRaises(OrderNotFound):
            orders.refund(repo_with_deleted_order(), 2)

    def test_b04(self):
        with self.assertRaises(OrderNotFound):
            orders.status_page(repo_with_deleted_order(), 2)

    def test_b05(self):
        with self.assertRaises(OrderNotFound):
            orders.reorder(repo_with_deleted_order(), catalog(), 2)

    def test_b06(self):
        with self.assertRaises(OrderNotFound):
            orders.add_admin_note(repo_with_deleted_order(), 2, "called customer")

    def test_b07(self):
        self.assertEqual(pricing.cart_total(catalog(), [("A1", 2), ("C3", 1)]), Decimal("24.98"))

    def test_b08(self):
        self.assertEqual(pricing.discounted_price(catalog().get("B2"), 10), Decimal("9.00"))

    def test_b09(self):
        names = [p.name for p in pricing.sort_by_price(catalog().all())]
        self.assertEqual(names, ["Bolt", "Widget", "Gadget"])

    def test_b10(self):
        self.assertEqual(pricing.tax_for(catalog().get("A1"), Decimal("0.2")), Decimal("2.00"))

    def test_b11(self):
        names = {p.name for p in pricing.filter_by_max_price(catalog().all(), Decimal("9.99"))}
        self.assertEqual(names, {"Widget", "Bolt"})

    def test_b12(self):
        repo, cat = OrderRepository(), catalog()
        order_id = handle_create_order(repo, cat, {"email": "ana@example.com", "items": [{"sku": "C3", "quantity": 2}]})
        inv = orders.invoice(repo, order_id)
        self.assertEqual(inv["lines"][0]["total"], Decimal("10.00"))
        self.assertEqual(inv["total"], Decimal("10.00"))
