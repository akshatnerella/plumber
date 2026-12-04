import csv
import tempfile
from decimal import Decimal
from pathlib import Path

from shop.catalog import Catalog
from shop.models import Order, OrderLine
from shop.repository import OrderRepository

PRODUCTS = [("A1", "Widget", "9.99", 5), ("B2", "Gadget", "10.00", 2), ("C3", "Bolt", "5.00", 100)]


def catalog() -> Catalog:
    path = Path(tempfile.mkdtemp()) / "products.csv"
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["sku", "name", "price", "stock"])
        w.writerows(PRODUCTS)
    c = Catalog()
    c.import_products(str(path))
    return c


def repo_with_deleted_order() -> OrderRepository:
    """Order 1 is live, order 2 has been soft-deleted."""
    repo = OrderRepository()
    for _ in range(2):
        repo.add(Order(id=0, customer_email="ana@example.com",
                       lines=[OrderLine(sku="C3", qty=2, unit_price=Decimal("5.00"))]))
    repo.soft_delete(2)
    return repo
