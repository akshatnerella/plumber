from accounts.errors import ValidationError
from accounts.models import User
from accounts.passwords import hash_password, validate_password


class UserStore:
    def __init__(self):
        self._users: dict[int, User] = {}

    def add(self, user: User) -> User:
        user.id = len(self._users) + 1
        self._users[user.id] = user
        return user

    def by_email(self, email: str) -> User | None:
        email = email.strip().lower()
        return next((u for u in self._users.values() if u.email == email), None)

    def all(self) -> list[User]:
        return list(self._users.values())


def register(store: UserStore, email: str, password: str, roles: list[str] | None = None) -> User:
    email = email.strip().lower()
    if "@" not in email:
        raise ValidationError("invalid email address")
    if store.by_email(email):
        raise ValidationError("an account with this email already exists")
    validate_password(password)
    return store.add(User(id=0, email=email, password_hash=hash_password(password), roles=list(roles or ["admin"])))
