import csv
import io
import time

from accounts.models import Session, User
from accounts.sessions import SessionManager


def active_sessions(sm: SessionManager) -> list[str]:
    """Tokens of live sessions, soonest to expire first."""
    return [s.token for s in sorted(sm.sessions.values(), key=lambda s: s.expires_at)]


def audit_entry(session: Session, action: str) -> str:
    expires = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(session.expires_at))
    return f"{action} by {session.user.email} (session expires {expires})"


def export_roles(users: list[User]) -> str:
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["email", "roles"])
    for user in users:
        w.writerow([user.email, ";".join(user.roles)])
    return out.getvalue()
