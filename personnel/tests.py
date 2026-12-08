from django.test import TestCase

from .models import StaffMember


class PersonnelTests(TestCase):
    def test_staff_identifier_is_unique(self):
        StaffMember.objects.create(full_name="A One", staff_identifier="S-1", operational_role=StaffMember.Role.VAN_SALES)
        duplicate = StaffMember(full_name="B Two", staff_identifier="S-1", operational_role=StaffMember.Role.VAN_SALES)
        with self.assertRaises(Exception):
            duplicate.full_clean()
