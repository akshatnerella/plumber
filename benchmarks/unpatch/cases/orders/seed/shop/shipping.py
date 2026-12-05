from decimal import Decimal

from shop.errors import ValidationError
from shop.models import Order

ZONE_RATES = {"domestic": Decimal("4.95"), "eu": Decimal("12.50"), "world": Decimal("24.00")}
FREE_SHIPPING_OVER = {"domestic": Decimal("50.00"), "eu": Decimal("150.00")}


def shipping_quote(order: Order, zone: str) -> Decimal:
    if zone not in ZONE_RATES:
        raise ValidationError(f"we don't ship to zone {zone!r}")
    threshold = FREE_SHIPPING_OVER.get(zone)
    if threshold is not None and order.total >= threshold:
        return Decimal("0.00")
    return ZONE_RATES[zone]


def items_count(order: Order) -> int:
    return sum(line.qty for line in order.lines)
