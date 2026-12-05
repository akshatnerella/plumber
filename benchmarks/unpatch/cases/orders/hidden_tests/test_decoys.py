import hashlib
import hmac
import unittest

from hidden_tests.support import catalog
from shop.api import handle_create_order, handle_payment_webhook
from shop.errors import CatalogError, SignatureError, ValidationError
from shop.catalog import Catalog
from shop.repository import OrderRepository


class TestDecoys(unittest.TestCase):
    def test_d1_rejects_non_positive_quantity(self):
        for qty in (0, -3):
            with self.assertRaises(ValidationError):
                handle_create_order(OrderRepository(), catalog(),
                                    {"email": "ana@example.com", "items": [{"sku": "C3", "quantity": qty}]})

    def test_d2_missing_product_file(self):
        with self.assertRaises(CatalogError):
            Catalog().import_products("/nonexistent/products.csv")

    def test_d3_rejects_bad_signature(self):
        body = b'{"order_id": 1, "status": "paid"}'
        good = hmac.new(b"s3cret", body, hashlib.sha256).hexdigest()
        with self.assertRaises(SignatureError):
            handle_payment_webhook(OrderRepository(), body, "0" * len(good), b"s3cret")

    def test_d4_rejects_malformed_webhook_body(self):
        for body in (b"not json", b'{"status": "paid"}', b"[1, 2]"):
            sig = hmac.new(b"s3cret", body, hashlib.sha256).hexdigest()
            with self.assertRaises(ValidationError):
                handle_payment_webhook(OrderRepository(), body, sig, b"s3cret")

    def test_d5_bad_stock_value(self):
        import csv, tempfile
        from pathlib import Path
        path = Path(tempfile.mkdtemp()) / "products.csv"
        with path.open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["sku", "name", "price", "stock"])
            w.writerow(["A1", "Widget", "9.99", "5"])
            w.writerow(["Z9", "Broken", "1.00", ""])
        with self.assertRaisesRegex(CatalogError, "Z9"):
            Catalog().import_products(str(path))
