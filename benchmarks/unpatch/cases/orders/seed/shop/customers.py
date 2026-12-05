from collections import defaultdict
from decimal import Decimal

from shop.models import Order
from shop.repository import OrderRepository


def order_history(repo: OrderRepository, email: str) -> list[Order]:
    orders = [repo.get(i) for i in repo.ids()]
    return [o for o in orders if o.customer_email == email]


def lifetime_value(repo: OrderRepository, email: str) -> Decimal:
    return sum((o.total for o in order_history(repo, email) if o.status != "refunded"), Decimal("0"))


def top_customers(repo: OrderRepository, n: int = 5) -> list[tuple[str, Decimal]]:
    totals: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    for order_id in repo.ids():
        order = repo.get(order_id)
        if order.status != "refunded":
            totals[order.customer_email] += order.total
    return sorted(totals.items(), key=lambda kv: kv[1], reverse=True)[:n]
