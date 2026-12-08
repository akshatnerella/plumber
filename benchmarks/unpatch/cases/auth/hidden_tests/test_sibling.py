import unittest

from accounts import permissions
from hidden_tests.support import PASSWORD, world


class TestSibling(unittest.TestCase):
    def test_l1_cleanup_expired(self):
        store, sm, clock = world()
        s = sm.login("ana@example.com", PASSWORD)
        r = sm.refresh_session(s.token)
        clock.advance(1801)
        self.assertEqual(sm.cleanup_expired(), 1)
        self.assertNotIn(r.token, sm.sessions)

    def test_l2_has_any_role(self):
        store, _, _ = world()
        self.assertFalse(permissions.has_any_role(store.by_email("ro@example.com"), ["admin", "billing"]))
