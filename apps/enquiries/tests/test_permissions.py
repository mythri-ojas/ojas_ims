from django.test import SimpleTestCase

from apps.accounts.models import User
from common.permissions import (
    can_convert_enquiries,
    can_manage_enquiries,
    can_view_enquiries,
)


class _FakeUser:
    def __init__(self, role, *, is_superuser=False, is_authenticated=True):
        self.role = role
        self.is_superuser = is_superuser
        self.is_authenticated = is_authenticated


class EnquiryPermissionHelperTests(SimpleTestCase):
    def test_finance_is_view_only(self):
        user = _FakeUser(User.Role.FINANCE)
        self.assertTrue(can_view_enquiries(user))
        self.assertFalse(can_manage_enquiries(user))
        self.assertFalse(can_convert_enquiries(user))

    def test_counsellor_can_manage_but_not_convert(self):
        user = _FakeUser(User.Role.COUNSELLOR)
        self.assertTrue(can_view_enquiries(user))
        self.assertTrue(can_manage_enquiries(user))
        self.assertFalse(can_convert_enquiries(user))

    def test_manager_has_full_enquiry_access(self):
        user = _FakeUser(User.Role.MANAGER)
        self.assertTrue(can_view_enquiries(user))
        self.assertTrue(can_manage_enquiries(user))
        self.assertTrue(can_convert_enquiries(user))

    def test_superuser_treated_as_admin(self):
        user = _FakeUser(User.Role.FINANCE, is_superuser=True)
        self.assertTrue(can_manage_enquiries(user))
        self.assertTrue(can_convert_enquiries(user))
