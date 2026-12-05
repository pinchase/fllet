from django.contrib.auth import get_user_model
from django.test import TestCase

from .models import AuditLog
from .services import record_change


class AuditTests(TestCase):
    def test_change_is_recorded_with_user_and_snapshots(self):
        user = get_user_model().objects.create_user(username="auditor", password="password")
        record_change(user=user, action="test", instance=user, reason="verification")
        audit = AuditLog.objects.get()
        self.assertEqual(audit.user, user)
        self.assertEqual(audit.reason, "verification")
        self.assertEqual(audit.new_values["username"], "auditor")
