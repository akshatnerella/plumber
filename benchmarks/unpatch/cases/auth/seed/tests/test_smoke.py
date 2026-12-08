import unittest

from accounts.errors import AuthError
from accounts.sessions import SessionManager
from accounts.store import UserStore, register


class FixedClock:
    def __call__(self):
        return 1_000.0


class TestSmoke(unittest.TestCase):
    def setUp(self):
        self.store = UserStore()
        register(self.store, "Ana@Example.com ", "a long enough passphrase")
        self.sm = SessionManager(self.store, FixedClock())

    def test_login_and_validity(self):
        s = self.sm.login("ana@example.com", "a long enough passphrase")
        self.assertTrue(self.sm.is_valid(s))
        self.assertEqual(self.sm.seconds_left(s), 1800)

    def test_wrong_password(self):
        with self.assertRaises(AuthError):
            self.sm.login("ana@example.com", "not the passphrase")

    def test_logout(self):
        s = self.sm.login("ana@example.com", "a long enough passphrase")
        self.sm.logout(s.token)
        self.assertFalse(self.sm.is_valid(s))


class TestApiKeys(unittest.TestCase):
    def test_create_and_authenticate(self):
        from accounts.api_keys import ApiKeyStore
        store = UserStore()
        user = register(store, "bo@example.com", "another long passphrase")
        keys = ApiKeyStore()
        presented = keys.create(user, "ci")
        self.assertEqual(keys.authenticate(presented), user.id)
        self.assertEqual(keys.for_user(user), ["ci"])
        with self.assertRaises(AuthError):
            keys.authenticate(presented + "x")
