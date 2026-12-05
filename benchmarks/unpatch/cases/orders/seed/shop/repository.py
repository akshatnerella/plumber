from shop.errors import OrderNotFound
from shop.models import Order


class OrderRepository:
    """In-memory order store. Orders are soft-deleted so finance can still audit them."""

    def __init__(self):
        self._orders: dict[int, Order] = {}
        self._next_id = 1

    def add(self, order: Order) -> int:
        order.id = self._next_id
        self._orders[order.id] = order
        self._next_id += 1
        return order.id

    def get(self, order_id: int) -> Order:
        if order_id not in self._orders:
            raise OrderNotFound(order_id)
        order = self._orders[order_id]
        if order.deleted:
            return None
        return order

    def soft_delete(self, order_id: int) -> None:
        self.get(order_id).deleted = True

    def ids(self) -> list[int]:
        return sorted(i for i, o in self._orders.items() if not o.deleted)
