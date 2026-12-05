import unittest
from decimal import Decimal

from shop import orders
from shop.models import Order, OrderLine
from shop.repository import OrderRepository


class TestSmoke(unittest.TestCase):
    def setUp(self):
        self.repo = OrderRepository()
        self.order_id = self.repo.add(Order(id=0, customer_email="ana@example.com",
                                            lines=[OrderLine("C3", 2, Decimal("5.00"))]))

    def test_invoice_total(self):
        self.assertEqual(orders.invoice(self.repo, self.order_id)["total"], Decimal("10.00"))

    def test_refund_paid_order(self):
        self.repo.get(self.order_id).status = "paid"
        self.assertEqual(orders.refund(self.repo, self.order_id), Decimal("10.00"))

    def test_admin_note(self):
        orders.add_admin_note(self.repo, self.order_id, "gift wrap")
        self.assertEqual(self.repo.get(self.order_id).notes, ["gift wrap"])


class TestCustomersAndShipping(unittest.TestCase):
    def test_lifetime_value_skips_refunds(self):
        from shop.customers import lifetime_value
        repo = OrderRepository()
        repo.add(Order(id=0, customer_email="bo@example.com", lines=[OrderLine("A1", 1, Decimal("9.99"))]))
        refunded = repo.add(Order(id=0, customer_email="bo@example.com", lines=[OrderLine("B2", 1, Decimal("10.00"))]))
        repo.get(refunded).status = "refunded"
        self.assertEqual(lifetime_value(repo, "bo@example.com"), Decimal("9.99"))

    def test_free_domestic_shipping_over_50(self):
        from shop.shipping import shipping_quote
        order = Order(id=1, customer_email="bo@example.com", lines=[OrderLine("C3", 10, Decimal("5.00"))])
        self.assertEqual(shipping_quote(order, "domestic"), Decimal("0.00"))
        self.assertEqual(shipping_quote(order, "world"), Decimal("24.00"))
