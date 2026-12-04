"""Helpers for the HTTP layer. Headers come from the outside world and are validated here."""

from accounts.errors import AuthError
from accounts.models import Session, User
from accounts.sessions import SessionManager

MENU = {"admin": "Admin panel", "billing": "Invoices"}


def parse_bearer(header: str) -> str:
    parts = header.split(" ")
    if len(parts) != 2 or parts[0] != "Bearer" or not parts[1]:
        raise AuthError("malformed Authorization header")
    return parts[1]


def cookie_header(sm: SessionManager, session: Session) -> str:
    return f"session={session.token}; Max-Age={sm.seconds_left(session)}; HttpOnly; Secure"


def menu_for(user: User) -> list[str]:
    return ["Home"] + [MENU[role] for role in user.roles if role in MENU]


def current_user(sm: SessionManager, header: str) -> User:
    session = sm.get(parse_bearer(header))
    if not sm.is_valid(session):
        raise AuthError("session expired")
    return session.user
