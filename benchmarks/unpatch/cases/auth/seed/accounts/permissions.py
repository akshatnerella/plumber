from accounts.errors import PermissionDenied
from accounts.models import User


def is_admin(user: User) -> bool:
    return "admin" in user.roles


def has_any_role(user: User, wanted: list[str]) -> bool:
    return any(role in user.roles for role in wanted)


def require_admin(user: User) -> None:
    if not is_admin(user):
        raise PermissionDenied(f"{user.email} is not an admin")


def role_count(user: User) -> int:
    return len(user.roles)


def display_roles(user: User) -> str:
    return ", ".join(user.roles)


def revoke_role(user: User, role: str) -> None:
    user.roles.remove(role)
