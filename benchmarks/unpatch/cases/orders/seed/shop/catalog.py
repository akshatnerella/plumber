import csv
import os

from shop.errors import CatalogError
from shop.models import Product


class Catalog:
    def __init__(self):
        self._products: dict[str, Product] = {}

    def import_products(self, path: str) -> int:
        """Load products from a CSV export of the inventory system. Returns how many were loaded."""
        if not os.path.exists(path):
            raise CatalogError(f"product file not found: {path}")
        with open(path, newline="") as f:
            rows = list(csv.DictReader(f))
        for row in rows:
            self._products[row["sku"]] = Product(
                sku=row["sku"],
                name=row["name"],
                price=row["price"],
                stock=int(row["stock"]),
            )
        return len(rows)

    def get(self, sku: str) -> Product:
        if sku not in self._products:
            raise CatalogError(f"unknown sku: {sku}")
        return self._products[sku]

    def all(self) -> list[Product]:
        return list(self._products.values())

    def add(self, product: Product) -> None:
        self._products[product.sku] = product
