from collections import defaultdict
from decimal import Decimal

from django.db.models import Sum
from django.utils import timezone

from audit.alerts import upsert_alert
from audit.models import OperationalAlert, SystemConfiguration
from audit.services import record_change, snapshot
from mileage.models import MileageRecord
from vehicles.models import Vehicle

from .models import FuelTransaction


def _date_filter(queryset, field, start, end):
    if start:
        queryset = queryset.filter(**{f"{field}__gte": start})
    if end:
        queryset = queryset.filter(**{f"{field}__lte": end})
    return queryset


def mileage_by_vehicle(start=None, end=None):
    result = defaultdict(int)
    records = _date_filter(MileageRecord.objects.all(), "recording_date", start, end)
    vehicle_dates = records.values_list("vehicle_id", "recording_date").distinct()
    for vehicle_id, recording_date in vehicle_dates:
        vehicle = Vehicle(pk=vehicle_id)
        distance = MileageRecord.daily_distance(vehicle, recording_date)
        if distance is not None and distance >= 0:
            result[vehicle_id] += distance
    return result


def efficiency_by_vehicle(start=None, end=None):
    mileage = mileage_by_vehicle(start, end)
    fuel = _date_filter(FuelTransaction.objects.select_related("vehicle"), "refuelling_date", start, end).values("vehicle_id", "vehicle__registration_number").annotate(litres=Sum("fuel_quantity_litres"), spend=Sum("amount_paid"))
    rows = []
    for item in fuel:
        kilometres = mileage.get(item["vehicle_id"], 0)
        litres = item["litres"] or Decimal("0")
        spend = item["spend"] or Decimal("0")
        rows.append({
            "vehicle_id": item["vehicle_id"],
            "vehicle": item["vehicle__registration_number"],
            "kilometres": kilometres,
            "litres": litres,
            "spend": spend,
            "km_per_litre": Decimal(kilometres) / litres if litres > 0 and kilometres > 0 else None,
            "cost_per_km": spend / Decimal(kilometres) if kilometres > 0 else None,
        })
    return rows


def efficiency_by_driver(start=None, end=None):
    driver_km = defaultdict(int)
    mileage_records = _date_filter(MileageRecord.objects.select_related("actual_operator"), "recording_date", start, end)
    for vehicle_id, recording_date in mileage_records.values_list("vehicle_id", "recording_date").distinct():
        vehicle = Vehicle(pk=vehicle_id)
        records = MileageRecord.objects.filter(vehicle_id=vehicle_id, recording_date=recording_date)
        morning = records.filter(session=MileageRecord.Session.MORNING).first()
        evening = records.filter(session=MileageRecord.Session.EVENING).first()
        distance = MileageRecord.daily_distance(vehicle, recording_date)
        operator_id = evening.actual_operator_id if evening else morning.actual_operator_id if morning else None
        if distance is not None and distance >= 0 and operator_id:
            driver_km[operator_id] += distance
    fuel = _date_filter(FuelTransaction.objects.filter(actual_operator__isnull=False).select_related("actual_operator"), "refuelling_date", start, end).values("actual_operator_id", "actual_operator__full_name").annotate(litres=Sum("fuel_quantity_litres"), spend=Sum("amount_paid"))
    rows = []
    for item in fuel:
        kilometres = driver_km.get(item["actual_operator_id"], 0)
        litres = item["litres"] or Decimal("0")
        spend = item["spend"] or Decimal("0")
        rows.append({
            "driver_id": item["actual_operator_id"],
            "driver": item["actual_operator__full_name"],
            "kilometres": kilometres,
            "litres": litres,
            "spend": spend,
            "km_per_litre": Decimal(kilometres) / litres if litres > 0 and kilometres > 0 else None,
            "cost_per_km": spend / Decimal(kilometres) if kilometres > 0 else None,
        })
    return rows


def fuel_anomaly_results(vehicle=None):
    configuration = SystemConfiguration.get_solo()
    results = []
    vehicles = [vehicle] if vehicle else Vehicle.objects.all()
    for target_vehicle in vehicles:
        records = FuelTransaction.objects.filter(vehicle=target_vehicle).select_related("vehicle", "actual_operator").order_by("refuelling_date", "id")
        previous_odometer = None
        rolling_efficiencies = []
        for record in records:
            reasons = []
            if record.vehicle.tank_capacity_litres and record.fuel_quantity_litres > record.vehicle.tank_capacity_litres:
                reasons.append(f"litres exceed tank capacity ({record.vehicle.tank_capacity_litres} L)")
            efficiency = None
            if previous_odometer is not None and record.odometer_reading is not None:
                distance = record.odometer_reading - previous_odometer
                if distance > 0 and record.fuel_quantity_litres > 0:
                    efficiency = Decimal(distance) / record.fuel_quantity_litres
            if efficiency is not None and rolling_efficiencies:
                window = rolling_efficiencies[-configuration.fuel_rolling_average_records:]
                average = sum(window, Decimal("0")) / Decimal(len(window))
                deviation = abs(efficiency - average) / average * Decimal("100") if average else Decimal("0")
                if deviation > configuration.fuel_anomaly_percentage:
                    reasons.append(f"km/L deviates {deviation.quantize(Decimal('0.01'))}% from rolling average {average.quantize(Decimal('0.01'))}")
            if record.odometer_reading is not None and (previous_odometer is None or record.odometer_reading > previous_odometer):
                previous_odometer = record.odometer_reading
            if efficiency is not None:
                rolling_efficiencies.append(efficiency)
            results.append({"record": record, "is_anomalous": bool(reasons), "reason": "; ".join(reasons), "efficiency": efficiency})
    return results


def update_fuel_anomalies(vehicle=None, user=None):
    results = fuel_anomaly_results(vehicle)
    checked_at = timezone.now()
    for result in results:
        record = result["record"]
        previous = snapshot(record) if record.is_anomalous != result["is_anomalous"] or record.anomaly_reason != result["reason"] else None
        record.is_anomalous = result["is_anomalous"]
        record.anomaly_reason = result["reason"]
        record.anomaly_checked_at = checked_at
        record.save(update_fields=["is_anomalous", "anomaly_reason", "anomaly_checked_at", "updated_at"])
        if previous is not None:
            record_change(user=user, action="anomaly_update", instance=record, previous=previous, reason=result["reason"] or "Fuel anomaly cleared")
    return results


def sync_fuel_anomaly_alerts(user=None):
    results = update_fuel_anomalies(user=user)
    fingerprints = []
    alerts = []
    for result in results:
        if not result["is_anomalous"]:
            continue
        record = result["record"]
        alert = upsert_alert(
            kind="fuel_anomaly",
            identifier=str(record.pk),
            severity=OperationalAlert.Severity.WARNING,
            title="Anomalous fuel record",
            message=f"{record.vehicle.registration_number} fuel record on {record.refuelling_date}: {result['reason']}.",
            vehicle=record.vehicle,
            staff_member=record.actual_operator,
            metadata={"fuel_transaction_id": record.pk, "reason": result["reason"]},
        )
        fingerprints.append(alert.fingerprint)
        alerts.append({"level": "warning", "title": "Anomalous fuel record", "message": alert.message})
    OperationalAlert.objects.filter(kind="fuel_anomaly", resolved=False).exclude(fingerprint__in=fingerprints).update(resolved=True)
    return alerts
