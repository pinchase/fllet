from datetime import date

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from audit.models import OperationalAlert
from personnel.models import StaffMember

from .models import ComplianceDocument, ServiceSchedule, Vehicle
from .services import generate_due_alerts, upcoming_items


class VehicleTests(TestCase):
    def test_inactive_driver_cannot_be_primary_assignment(self):
        staff = StaffMember.objects.create(full_name="Inactive Driver", operational_role=StaffMember.Role.VAN_SALES, employment_status=StaffMember.EmploymentStatus.INACTIVE)
        vehicle = Vehicle(registration_number="KAA 001A", vehicle_type=Vehicle.VehicleType.VAN, work_type=Vehicle.WorkType.DELIVERY, assigned_driver=staff)
        with self.assertRaises(ValidationError):
            vehicle.full_clean()

    def test_registration_is_unique(self):
        Vehicle.objects.create(registration_number="KAA 002A", vehicle_type=Vehicle.VehicleType.VAN, work_type=Vehicle.WorkType.SALES)
        duplicate = Vehicle(registration_number="KAA 002A", vehicle_type=Vehicle.VehicleType.CAR, work_type=Vehicle.WorkType.BOTH)
        with self.assertRaises(ValidationError):
            duplicate.full_clean()

    def test_service_schedule_calculates_next_due_values(self):
        vehicle = Vehicle.objects.create(registration_number="KAA 003A", vehicle_type=Vehicle.VehicleType.VAN, work_type=Vehicle.WorkType.DELIVERY)
        schedule = ServiceSchedule.objects.create(vehicle=vehicle, interval_kilometres=5000, interval_days=90, last_service_date=date(2026, 1, 1), last_service_odometer=10000)
        self.assertEqual(schedule.next_due_date, date(2026, 4, 1))
        self.assertEqual(schedule.next_due_odometer, 15000)

    def test_missing_service_baseline_is_upcoming_and_alert_is_not_duplicated(self):
        vehicle = Vehicle.objects.create(registration_number="KAA 004A", vehicle_type=Vehicle.VehicleType.VAN, work_type=Vehicle.WorkType.DELIVERY)
        ServiceSchedule.objects.create(vehicle=vehicle, interval_days=90)
        items = upcoming_items(today=date(2026, 1, 1))
        self.assertEqual(items[0]["status"], "missing_baseline")
        generate_due_alerts(today=date(2026, 1, 1))
        generate_due_alerts(today=date(2026, 1, 1))
        self.assertEqual(OperationalAlert.objects.filter(kind="service_due").count(), 1)

    def test_compliance_document_requires_one_owner_and_valid_dates(self):
        vehicle = Vehicle.objects.create(registration_number="KAA 005A", vehicle_type=Vehicle.VehicleType.VAN, work_type=Vehicle.WorkType.DELIVERY)
        invalid = ComplianceDocument(document_type=ComplianceDocument.DocumentType.INSURANCE, document_number="I-1", issue_date=date(2026, 2, 1), expiry_date=date(2026, 1, 1))
        with self.assertRaises(ValidationError):
            invalid.full_clean()
        valid = ComplianceDocument.objects.create(vehicle=vehicle, document_type=ComplianceDocument.DocumentType.INSURANCE, document_number="I-2", issue_date=date(2026, 1, 1), expiry_date=date(2026, 12, 31))
        self.assertEqual(valid.vehicle, vehicle)

    def test_anonymous_users_cannot_open_vehicle_entry(self):
        response = self.client.get("/vehicles/new/")
        self.assertEqual(response.status_code, 302)

    def test_viewer_cannot_create_vehicle(self):
        user = get_user_model().objects.create_user(username="viewer", password="password")
        from django.contrib.auth.models import Group

        user.groups.add(Group.objects.create(name="Viewer"))
        self.client.login(username="viewer", password="password")
        response = self.client.post("/vehicles/new/", {"registration_number": "KZZ 999Z"})
        self.assertEqual(response.status_code, 403)
