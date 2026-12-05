from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase

from vehicles.models import Vehicle

from .models import DeliveryRecord


class DeliveryTests(TestCase):
    def test_returns_cannot_exceed_deliveries(self):
        vehicle = Vehicle.objects.create(registration_number="KDD 303D", vehicle_type=Vehicle.VehicleType.VAN, work_type=Vehicle.WorkType.DELIVERY)
        record = DeliveryRecord(delivery_date="2026-01-01", vehicle=vehicle, number_of_deliveries=2, number_of_returns=3, total_quantity_delivered=Decimal("1"), total_delivery_value=Decimal("1"))
        with self.assertRaises(ValidationError):
            record.full_clean()
