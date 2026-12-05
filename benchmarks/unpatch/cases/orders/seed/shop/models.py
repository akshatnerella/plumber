from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal


@dataclass
class Product:
    sku: str
    name: str
    price: Decimal
    stock: int


@dataclass
class OrderLine:
    sku: str
    qty: int
    unit_price: Decimal

    @property
    def total(self) -> Decimal:
        return self.unit_price * self.qty


@dataclass
class Order:
    id: int
    customer_email: str
    lines: list[OrderLine]
    status: str = "pending"
    placed_on: date = field(default_factory=date.today)
    deleted: bool = False
    notes: list[str] = field(default_factory=list)

    @property
    def total(self) -> Decimal:
        return sum((line.total for line in self.lines), Decimal("0"))
