import unittest

from accounts import web
from accounts.errors import AuthError, RateLimited, ValidationError
from accounts.store import UserStore, register
from hidden_tests.support import PASSWORD, world


class TestDecoys(unittest.TestCase):
    def test_d1_short_password_rejected(self):
        with self.assertRaises(ValidationError):
            register(UserStore(), "new@example.com", "short")

    def test_d2_login_rate_limited(self):
        _, sm, _ = world()
        for _ in range(5):
            with self.assertRaises(AuthError):
                sm.login("ana@example.com", "wrong password!!")
        with self.assertRaises(RateLimited):
            sm.login("ana@example.com", PASSWORD)

    def test_d3_malformed_bearer_rejected(self):
        for header in ("Token abc", "Bearer ", "", "Bearer a b"):
            with self.assertRaises(AuthError):
                web.parse_bearer(header)

    def test_d4_missing_authorization_header(self):
        _, sm, _ = world()
        with self.assertRaises(AuthError):
            web.current_user(sm, None)

    def test_d5_sso_row_without_email(self):
        from accounts.sso import import_sso_users
        with self.assertRaises(ValidationError):
            import_sso_users(UserStore(), [{"roles": "admin"}])
