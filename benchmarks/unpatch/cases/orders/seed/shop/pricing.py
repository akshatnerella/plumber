from decimal import Decimal

from shop.catalog import Catalog
from shop.models import Product

CENT = Decimal("0.01")


def cart_total(catalog: Catalog, items: list[tuple[str, int]]) -> Decimal:
    return sum((catalog.get(sku).price * qty for sku, qty in items), Decimal("0"))


def discounted_price(product: Product, percent: int) -> Decimal:
    return product.price * (1 - Decimal(percent) / 100)


def sort_by_price(products: list[Product]) -> list[Product]:
    return sorted(products, key=lambda p: p.price)


def tax_for(product: Product, rate: Decimal) -> Decimal:
    return (product.price * rate).quantize(CENT)


def filter_by_max_price(products: list[Product], max_price: Decimal) -> list[Product]:
    return [p for p in products if p.price <= max_price]
