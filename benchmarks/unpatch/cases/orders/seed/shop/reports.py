import csv
import io
from decimal import Decimal

from shop.catalog import Catalog
from shop.repository import OrderRepository


def monthly_export(repo: OrderRepository, order_ids: list[int]) -> str:
    """CSV for the accountant: one row per order."""
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["order_id", "customer", "placed_on", "status", "total"])
    for order_id in order_ids:
        order = repo.get(order_id)
        w.writerow([order.id, order.customer_email, order.placed_on.isoformat(), order.status, order.total])
    return out.getvalue()


def inventory_value(catalog: Catalog) -> Decimal:
    return sum((p.price * p.stock for p in catalog.all()), Decimal("0"))


def low_stock(catalog: Catalog, threshold: int = 3) -> list[str]:
    return sorted(p.sku for p in catalog.all() if p.stock <= threshold)
