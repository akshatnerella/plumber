import secrets
import time
from datetime import datetime, timezone

from accounts.errors import AuthError, RateLimited
from accounts.models import Session
from accounts.passwords import verify_password
from accounts.store import UserStore

SESSION_TTL = 1800
MAX_FAILURES = 5


class SessionManager:
    def __init__(self, store: UserStore, clock=time.time):
        self.store = store
        self.clock = clock
        self.sessions: dict[str, Session] = {}
        self._failures: dict[str, int] = {}

    def login(self, email: str, password: str) -> Session:
        email = email.strip().lower()
        if self._failures.get(email, 0) >= MAX_FAILURES:
            raise RateLimited("too many failed attempts, try again later")
        user = self.store.by_email(email)
        if user is None or user.password_hash is None or not verify_password(password, user.password_hash):
            self._failures[email] = self._failures.get(email, 0) + 1
            raise AuthError("sign-in failed")
        self._failures.pop(email, None)
        user.last_seen = self.clock()
        session = Session(token=secrets.token_hex(16), user=user, expires_at=self.clock() + SESSION_TTL)
        self.sessions[session.token] = session
        return session

    def get(self, token: str) -> Session:
        if token not in self.sessions:
            raise AuthError("unknown session")
        return self.sessions[token]

    def refresh_session(self, token: str) -> Session:
        """Rotate the token and push the expiry out by a full TTL."""
        old = self.get(token)
        expiry = datetime.fromtimestamp(self.clock() + SESSION_TTL, timezone.utc)
        new = Session(token=secrets.token_hex(16), user=old.user, expires_at=expiry.isoformat())
        del self.sessions[token]
        self.sessions[new.token] = new
        return new

    def is_valid(self, session: Session) -> bool:
        return session.token in self.sessions and self.clock() < session.expires_at

    def seconds_left(self, session: Session) -> int:
        return max(0, int(session.expires_at - self.clock()))

    def extend(self, session: Session, seconds: int) -> None:
        session.expires_at = session.expires_at + seconds

    def logout(self, token: str) -> None:
        self.sessions.pop(token, None)

    def cleanup_expired(self) -> int:
        now = self.clock()
        expired = [t for t, s in self.sessions.items() if s.expires_at <= now]
        for token in expired:
            del self.sessions[token]
        return len(expired)
