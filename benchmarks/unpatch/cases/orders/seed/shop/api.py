"""JSON request layer: everything arriving from outside is validated here."""

import hashlib
import hmac
import json

from shop.catalog import Catalog
from shop.errors import SignatureError, ValidationError
from shop.models import Order, OrderLine
from shop.repository import OrderRepository


def handle_create_order(repo: OrderRepository, catalog: Catalog, payload: dict) -> int:
    email = payload.get("email")
    if not isinstance(email, str) or "@" not in email:
        raise ValidationError("a valid email is required")
    items = payload.get("items")
    if not isinstance(items, list) or not items:
        raise ValidationError("at least one item is required")
    lines = []
    for item in items:
        qty = item.get("quantity")
        if not isinstance(qty, int) or qty <= 0:
            raise ValidationError(f"quantity must be a positive integer, got {qty!r}")
        product = catalog.get(item.get("sku"))
        lines.append(OrderLine(product.sku, qty, product.price))
    return repo.add(Order(id=0, customer_email=email, lines=lines))


def handle_payment_webhook(repo: OrderRepository, body: bytes, signature: str, secret: bytes) -> None:
    expected = hmac.new(secret, body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        raise SignatureError("payment webhook signature mismatch")
    event = json.loads(body)
    repo.get(event["order_id"]).status = event["status"]
