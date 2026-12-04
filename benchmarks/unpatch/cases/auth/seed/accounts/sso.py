from accounts.models import User
from accounts.store import UserStore


def import_sso_users(store: UserStore, rows: list[dict]) -> int:
    """Import users from the identity provider's nightly export. Returns how many were added."""
    added = 0
    for row in rows:
        email = row["email"].strip().lower()
        if store.by_email(email):
            continue
        store.add(User(id=0, email=email, password_hash=None, roles=row["roles"], source="sso"))
        added += 1
    return added
