from dataclasses import dataclass, field


@dataclass
class User:
    id: int
    email: str
    password_hash: str | None
    roles: list[str] = field(default_factory=list)
    source: str = "native"
    last_seen: float | None = None


@dataclass
class Session:
    token: str
    user: User
    expires_at: float
