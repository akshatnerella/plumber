import hashlib
import secrets
from dataclasses import dataclass

from accounts.errors import AuthError
from accounts.models import User

PREFIX = "ak_"


@dataclass
class ApiKey:
    key_id: str
    user_id: int
    label: str
    digest: str


class ApiKeyStore:
    """Keys are shown to the user once; only a SHA-256 digest is kept."""

    def __init__(self):
        self._keys: dict[str, ApiKey] = {}

    def create(self, user: User, label: str) -> str:
        key_id = secrets.token_hex(4)
        secret = secrets.token_urlsafe(24)
        self._keys[key_id] = ApiKey(key_id, user.id, label, hashlib.sha256(secret.encode()).hexdigest())
        return f"{PREFIX}{key_id}.{secret}"

    def authenticate(self, presented: str) -> int:
        if not presented.startswith(PREFIX) or "." not in presented:
            raise AuthError("malformed API key")
        key_id, secret = presented[len(PREFIX):].split(".", 1)
        key = self._keys.get(key_id)
        if key is None or not secrets.compare_digest(key.digest, hashlib.sha256(secret.encode()).hexdigest()):
            raise AuthError("invalid API key")
        return key.user_id

    def for_user(self, user: User) -> list[str]:
        return sorted(k.label for k in self._keys.values() if k.user_id == user.id)

    def revoke(self, key_id: str) -> None:
        self._keys.pop(key_id, None)
