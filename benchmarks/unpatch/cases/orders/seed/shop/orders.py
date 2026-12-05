from decimal import Decimal

from shop.catalog import Catalog
from shop.models import Order, OrderLine
from shop.repository import OrderRepository

REFUNDABLE = {"paid", "shipped"}


def invoice(repo: OrderRepository, order_id: int) -> dict:
    order = repo.get(order_id)
    return {
        "order_id": order.id,
        "customer": order.customer_email,
        "lines": [{"sku": l.sku, "qty": l.qty, "unit_price": l.unit_price, "total": l.total} for l in order.lines],
        "total": order.total,
    }


def receipt_email(repo: OrderRepository, order_id: int) -> str:
    order = repo.get(order_id)
    lines = "\n".join(f"  {l.qty} x {l.sku}  {l.total}" for l in order.lines)
    return f"To: {order.customer_email}\nSubject: Your order #{order.id}\n\n{lines}\n\nTotal: {order.total}\n"


def refund(repo: OrderRepository, order_id: int) -> Decimal:
    order = repo.get(order_id)
    if order.status not in REFUNDABLE:
        return Decimal("0")
    order.status = "refunded"
    return order.total


def status_page(repo: OrderRepository, order_id: int) -> str:
    order = repo.get(order_id)
    return f"Order #{order.id} placed {order.placed_on:%d %b %Y}: {order.status}"


def reorder(repo: OrderRepository, catalog: Catalog, order_id: int) -> int:
    """Place the same items again at today's prices."""
    old = repo.get(order_id)
    lines = [OrderLine(l.sku, l.qty, catalog.get(l.sku).price) for l in old.lines]
    return repo.add(Order(id=0, customer_email=old.customer_email, lines=lines))


def add_admin_note(repo: OrderRepository, order_id: int, note: str) -> None:
    repo.get(order_id).notes.append(note)
