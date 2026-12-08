class ShopError(Exception):
    """Base class for errors the request layer turns into responses."""


class OrderNotFound(ShopError):
    pass


class ValidationError(ShopError):
    pass


class CatalogError(ShopError):
    pass


class SignatureError(ShopError):
    pass
