from datetime import date

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from vehicles.models import Vehicle

from .models import MileageRecord


class MileageTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="operator", password="password")
        self.vehicle = Vehicle.objects.create(registration_number="KBB 101B", vehicle_type=Vehicle.VehicleType.VAN, work_type=Vehicle.WorkType.BOTH)

    def test_daily_distance_requires_both_readings(self):
        MileageRecord.objects.create(vehicle=self.vehicle, recording_date=date(2026, 1, 1), session=MileageRecord.Session.MORNING, odometer_reading=100, recorded_by=self.user)
        self.assertIsNone(MileageRecord.daily_distance(self.vehicle, date(2026, 1, 1)))
        MileageRecord.objects.create(vehicle=self.vehicle, recording_date=date(2026, 1, 1), session=MileageRecord.Session.EVENING, odometer_reading=160, recorded_by=self.user)
        self.assertEqual(MileageRecord.daily_distance(self.vehicle, date(2026, 1, 1)), 60)

    def test_unavailable_reading_does_not_accept_odometer(self):
        record = MileageRecord(vehicle=self.vehicle, recording_date=date(2026, 1, 2), session=MileageRecord.Session.MORNING, reading_status=MileageRecord.ReadingStatus.UNAVAILABLE, odometer_reading=100)
        with self.assertRaises(ValidationError):
            record.full_clean()

    def test_duplicate_session_is_rejected(self):
        MileageRecord.objects.create(vehicle=self.vehicle, recording_date=date(2026, 1, 3), session=MileageRecord.Session.MORNING, odometer_reading=100, recorded_by=self.user)
        duplicate = MileageRecord(vehicle=self.vehicle, recording_date=date(2026, 1, 3), session=MileageRecord.Session.MORNING, odometer_reading=101, recorded_by=self.user)
        with self.assertRaises(ValidationError):
            duplicate.full_clean()
