from dataclasses import dataclass


@dataclass
class Item:
    name: str
    price: int


CATALOG = {"a": Item("apple", 3), "b": Item("bread", 5)}


def find(key):
    return CATALOG.get(key)


def label(key):
    return find(key).name.upper()


def price(key):
    return find(key).price * 100


def describe(key):
    item = find(key)
    return f"{item.name}: {item.price}"


def parse_qty(text):
    qty = int(text)
    if qty < 0:
        raise ValueError("quantity must be non-negative")
    return qty
