from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase

from audit.models import AuditLog


class AccountManagementTests(TestCase):
    def setUp(self):
        self.admin_group = Group.objects.create(name="Administrator")
        self.entry_group = Group.objects.create(name="Data Entry Officer")
        self.admin = get_user_model().objects.create_user(username="admin", password="AdminPassword!123")
        self.admin.groups.add(self.admin_group)

    def test_admin_can_create_account_and_assign_role(self):
        self.client.login(username="admin", password="AdminPassword!123")
        response = self.client.post(
            "/accounts/new/",
            {
                "username": "operations-user",
                "first_name": "Operations",
                "last_name": "User",
                "email": "operations@example.com",
                "role": "Data Entry Officer",
                "password1": "SecurePassword!123",
                "password2": "SecurePassword!123",
            },
        )

        self.assertRedirects(response, "/accounts/")
        created = get_user_model().objects.get(username="operations-user")
        self.assertTrue(created.check_password("SecurePassword!123"))
        self.assertFalse(created.is_staff)
        self.assertFalse(created.is_superuser)
        self.assertEqual(list(created.groups.values_list("name", flat=True)), ["Data Entry Officer"])
        audit = AuditLog.objects.get(model_name="User", object_id=str(created.pk))
        self.assertNotIn("password", audit.new_values)

    def test_anonymous_users_are_redirected(self):
        response = self.client.get("/accounts/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response["Location"])

    def test_non_admin_users_cannot_manage_accounts(self):
        user = get_user_model().objects.create_user(username="entry", password="EntryPassword!123")
        user.groups.add(self.entry_group)
        self.client.login(username="entry", password="EntryPassword!123")
        self.assertEqual(self.client.get("/accounts/").status_code, 403)
        self.assertEqual(self.client.get("/accounts/new/").status_code, 403)
