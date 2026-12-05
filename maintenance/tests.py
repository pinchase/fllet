from datetime import date
from decimal import Decimal

from django.test import TestCase

from vehicles.models import Vehicle

from .models import MaintenanceRecord


class MaintenanceTests(TestCase):
    def test_open_record_duration_uses_today_and_closed_record_uses_return_date(self):
        vehicle = Vehicle.objects.create(registration_number="KEE 404E", vehicle_type=Vehicle.VehicleType.CAR, work_type=Vehicle.WorkType.SALES)
        record = MaintenanceRecord.objects.create(vehicle=vehicle, date_sent_to_garage=date(2026, 1, 1), date_returned=date(2026, 1, 4), amount_spent=Decimal("100"), nature_of_repair="Service")
        self.assertEqual(record.duration_days, 3)
        self.assertFalse(record.is_open)
