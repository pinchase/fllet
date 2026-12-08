from decimal import Decimal

from django.test import TestCase

from audit.models import OperationalAlert, SystemConfiguration
from personnel.models import StaffMember
from mileage.models import MileageRecord
from vehicles.models import Vehicle

from .analytics import efficiency_by_driver, efficiency_by_vehicle, sync_fuel_anomaly_alerts, update_fuel_anomalies
from .models import FuelTransaction


class FuelTests(TestCase):
    def test_cost_per_litre_is_calculated_without_calling_it_consumption(self):
        vehicle = Vehicle.objects.create(registration_number="KCC 202C", vehicle_type=Vehicle.VehicleType.LORRY, work_type=Vehicle.WorkType.DELIVERY)
        transaction = FuelTransaction.objects.create(refuelling_date="2026-01-01", vehicle=vehicle, fuel_quantity_litres=Decimal("50"), amount_paid=Decimal("7500"))
        self.assertEqual(transaction.cost_per_litre, Decimal("150"))

    def test_tank_capacity_anomaly_is_persisted(self):
        vehicle = Vehicle.objects.create(registration_number="KCC 203C", vehicle_type=Vehicle.VehicleType.VAN, work_type=Vehicle.WorkType.DELIVERY, tank_capacity_litres=Decimal("50"))
        FuelTransaction.objects.create(refuelling_date="2026-01-01", vehicle=vehicle, fuel_quantity_litres=Decimal("60"), amount_paid=Decimal("9000"))
        results = update_fuel_anomalies(vehicle)
        self.assertTrue(results[0]["is_anomalous"])
        self.assertIn("tank capacity", FuelTransaction.objects.get(vehicle=vehicle).anomaly_reason)

    def test_anomaly_alert_is_not_duplicated(self):
        vehicle = Vehicle.objects.create(registration_number="KCC 206C", vehicle_type=Vehicle.VehicleType.VAN, work_type=Vehicle.WorkType.DELIVERY, tank_capacity_litres=Decimal("50"))
        FuelTransaction.objects.create(refuelling_date="2026-01-01", vehicle=vehicle, fuel_quantity_litres=Decimal("60"), amount_paid=Decimal("9000"))
        sync_fuel_anomaly_alerts()
        sync_fuel_anomaly_alerts()
        self.assertEqual(OperationalAlert.objects.filter(kind="fuel_anomaly").count(), 1)

    def test_rolling_efficiency_anomaly_uses_configured_threshold(self):
        config = SystemConfiguration.get_solo()
        config.fuel_anomaly_percentage = Decimal("10")
        config.fuel_rolling_average_records = 1
        config.save()
        vehicle = Vehicle.objects.create(registration_number="KCC 204C", vehicle_type=Vehicle.VehicleType.VAN, work_type=Vehicle.WorkType.DELIVERY)
        FuelTransaction.objects.create(refuelling_date="2026-01-01", vehicle=vehicle, fuel_quantity_litres=Decimal("10"), amount_paid=Decimal("1000"), odometer_reading=1000)
        FuelTransaction.objects.create(refuelling_date="2026-01-02", vehicle=vehicle, fuel_quantity_litres=Decimal("10"), amount_paid=Decimal("1000"), odometer_reading=1100)
        FuelTransaction.objects.create(refuelling_date="2026-01-03", vehicle=vehicle, fuel_quantity_litres=Decimal("5"), amount_paid=Decimal("500"), odometer_reading=1200)
        results = update_fuel_anomalies(vehicle)
        self.assertFalse(results[1]["is_anomalous"])
        self.assertTrue(results[2]["is_anomalous"])

    def test_efficiency_calculations_handle_zero_distance_and_driver(self):
        driver = StaffMember.objects.create(full_name="Driver One", operational_role=StaffMember.Role.VAN_SALES)
        vehicle = Vehicle.objects.create(registration_number="KCC 205C", vehicle_type=Vehicle.VehicleType.VAN, work_type=Vehicle.WorkType.DELIVERY)
        MileageRecord.objects.create(vehicle=vehicle, recording_date="2026-01-01", session="morning", odometer_reading=100, actual_operator=driver)
        MileageRecord.objects.create(vehicle=vehicle, recording_date="2026-01-01", session="evening", odometer_reading=100, actual_operator=driver)
        FuelTransaction.objects.create(refuelling_date="2026-01-01", vehicle=vehicle, fuel_quantity_litres=Decimal("10"), amount_paid=Decimal("1000"), actual_operator=driver)
        vehicle_row = efficiency_by_vehicle("2026-01-01", "2026-01-01")[0]
        driver_row = efficiency_by_driver("2026-01-01", "2026-01-01")[0]
        self.assertIsNone(vehicle_row["km_per_litre"])
        self.assertIsNone(vehicle_row["cost_per_km"])
        self.assertIsNone(driver_row["km_per_litre"])
