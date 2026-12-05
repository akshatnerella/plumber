import unittest

from accounts import admin, permissions, web
from hidden_tests.support import PASSWORD, T0, world


class TestRepro(unittest.TestCase):
    def refreshed(self):
        store, sm, clock = world()
        s = sm.login("ana@example.com", PASSWORD)
        return sm, clock, sm.refresh_session(s.token)

    def test_b01(self):
        sm, clock, r = self.refreshed()
        self.assertTrue(sm.is_valid(r))
        clock.advance(1801)
        self.assertFalse(sm.is_valid(r))

    def test_b03(self):
        sm, _, r = self.refreshed()
        self.assertEqual(sm.seconds_left(r), 1800)

    def test_b05(self):
        sm, _, r = self.refreshed()
        self.assertEqual(web.cookie_header(sm, r), f"session={r.token}; Max-Age=1800; HttpOnly; Secure")

    def test_b07(self):
        store, sm, clock = world()
        b = sm.login("ana@example.com", PASSWORD)
        clock.advance(600)
        a = sm.login("ana@example.com", PASSWORD)
        r = sm.refresh_session(a.token)
        self.assertEqual(admin.active_sessions(sm), [b.token, r.token])

    def test_b09(self):
        _, _, r = self.refreshed()
        self.assertEqual(admin.audit_entry(r, "password change"),
                         "password change by ana@example.com (session expires 2023-11-14 22:43 UTC)")

    def test_b11(self):
        sm, _, r = self.refreshed()
        sm.extend(r, 600)
        self.assertEqual(r.expires_at, T0 + 2400)

    def test_b02(self):
        store, _, _ = world()
        self.assertFalse(permissions.is_admin(store.by_email("ro@example.com")))
        self.assertTrue(permissions.is_admin(store.by_email("kim@example.com")))

    def test_b04(self):
        store, _, _ = world()
        self.assertEqual(permissions.role_count(store.by_email("kim@example.com")), 2)

    def test_b06(self):
        store, _, _ = world()
        self.assertEqual(permissions.display_roles(store.by_email("kim@example.com")), "admin, billing")

    def test_b08(self):
        store, _, _ = world()
        user = store.by_email("kim@example.com")
        permissions.revoke_role(user, "billing")
        self.assertEqual(user.roles, ["admin"])

    def test_b10(self):
        store, _, _ = world()
        self.assertEqual(web.menu_for(store.by_email("kim@example.com")), ["Home", "Admin panel", "Invoices"])

    def test_b12(self):
        store, _, _ = world()
        self.assertEqual(admin.export_roles([store.by_email("kim@example.com")]),
                         "email,roles\r\nkim@example.com,admin;billing\r\n")
