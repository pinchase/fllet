from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase

from vehicles.models import Vehicle
from mileage.models import MileageRecord
from .services import build_dashboard


class DashboardTests(TestCase):
    def test_authenticated_dashboard_upcoming_and_reports_render(self):
        user = get_user_model().objects.create_superuser(username="manager", password="password", email="manager@example.com")
        self.client.force_login(user)
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/dashboard/upcoming/").status_code, 200)
        self.assertEqual(self.client.get("/reports/?report=performance").status_code, 200)

    def test_refurbished_module_pages_render(self):
        user = get_user_model().objects.create_superuser(username="admin", password="password", email="admin@example.com")
        self.client.force_login(user)
        paths = [
            "/vehicles/", "/vehicles/new/", "/vehicles/schedules/", "/vehicles/schedules/new/", "/vehicles/compliance/", "/vehicles/compliance/new/",
            "/personnel/", "/personnel/new/", "/mileage/", "/mileage/new/", "/fuel/", "/fuel/new/", "/deliveries/", "/deliveries/new/",
            "/maintenance/", "/maintenance/new/", "/imports/", "/imports/history/",
        ]
        for path in paths:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)

    def test_dashboard_counts_only_complete_mileage_pairs(self):
        vehicle = Vehicle.objects.create(registration_number="KFF 505F", vehicle_type=Vehicle.VehicleType.VAN, work_type=Vehicle.WorkType.BOTH)
        MileageRecord.objects.create(vehicle=vehicle, recording_date=date(2026, 1, 1), session="morning", odometer_reading=10)
        self.assertEqual(build_dashboard(date(2026, 1, 1), date(2026, 1, 1))["mileage"]["total"], 0)
        MileageRecord.objects.create(vehicle=vehicle, recording_date=date(2026, 1, 1), session="evening", odometer_reading=30)
        self.assertEqual(build_dashboard(date(2026, 1, 1), date(2026, 1, 1))["mileage"]["total"], 20)

    def test_cost_per_km_is_blank_when_distance_is_zero(self):
        vehicle = Vehicle.objects.create(registration_number="KFF 506F", vehicle_type=Vehicle.VehicleType.VAN, work_type=Vehicle.WorkType.BOTH)
        MileageRecord.objects.create(vehicle=vehicle, recording_date=date(2026, 1, 1), session="morning", odometer_reading=10)
        MileageRecord.objects.create(vehicle=vehicle, recording_date=date(2026, 1, 1), session="evening", odometer_reading=10)
        self.assertIsNone(build_dashboard(date(2026, 1, 1), date(2026, 1, 1))["fuel"]["cost_per_km"])
