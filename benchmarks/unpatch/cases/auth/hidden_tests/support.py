from accounts.sessions import SessionManager
from accounts.sso import import_sso_users
from accounts.store import UserStore, register

T0 = 1_700_000_000
PASSWORD = "correct horse battery"


class Clock:
    def __init__(self, t=T0):
        self.t = float(t)

    def __call__(self):
        return self.t

    def advance(self, seconds):
        self.t += seconds


def world():
    """A store with one native user and two SSO users, and a session manager on a fake clock."""
    store = UserStore()
    register(store, "ana@example.com", PASSWORD)
    import_sso_users(store, [
        {"email": "sso@example.com", "roles": "admin,billing"},
        {"email": "ro@example.com", "roles": "sysadmin-readonly"},
    ])
    clock = Clock()
    return store, SessionManager(store, clock), clock
