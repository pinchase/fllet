from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Sum
from django.utils import timezone

from audit.models import SystemConfiguration
from deliveries.models import DeliveryRecord
from fuel.analytics import efficiency_by_vehicle, sync_fuel_anomaly_alerts
from fuel.models import FuelTransaction
from maintenance.models import MaintenanceRecord
from mileage.models import MileageRecord
from vehicles.models import Vehicle


def selected_period(params):
    today = timezone.localdate()
    preset = params.get("period", "month")
    if preset == "today":
        return today, today, "Today"
    if preset == "yesterday":
        yesterday = today - timedelta(days=1)
        return yesterday, yesterday, "Yesterday"
    if preset == "week":
        return today - timedelta(days=today.weekday()), today, "This week"
    if preset == "previous_month":
        first = today.replace(day=1)
        previous_end = first - timedelta(days=1)
        return previous_end.replace(day=1), previous_end, "Previous month"
    if preset == "custom":
        try:
            start = date.fromisoformat(params.get("start", ""))
            end = date.fromisoformat(params.get("end", ""))
            if end >= start:
                return start, end, "Custom range"
        except ValueError:
            pass
    return today.replace(day=1), today, "This month"


def _mileage_total(vehicles, start, end):
    total = 0
    by_vehicle = []
    incomplete = []
    negative = []
    not_recorded = []
    for vehicle in vehicles:
        vehicle_total = 0
        has_record = False
        cursor = start
        while cursor <= end:
            records = MileageRecord.objects.filter(vehicle=vehicle, recording_date=cursor)
            morning = records.filter(session=MileageRecord.Session.MORNING).first()
            evening = records.filter(session=MileageRecord.Session.EVENING).first()
            if morning or evening:
                has_record = True
            distance = MileageRecord.daily_distance(vehicle, cursor)
            if distance is None:
                if morning or evening:
                    incomplete.append({"vehicle": vehicle.registration_number, "date": cursor})
            elif distance < 0:
                negative.append({"vehicle": vehicle.registration_number, "date": cursor, "distance": distance})
            else:
                total += distance
                vehicle_total += distance
            cursor += timedelta(days=1)
        if vehicle_total or has_record:
            by_vehicle.append({"vehicle": vehicle.registration_number, "total": vehicle_total})
        elif not has_record:
            not_recorded.append(vehicle.registration_number)
    return total, by_vehicle, incomplete, negative, not_recorded


def build_dashboard(start, end):
    vehicles = list(Vehicle.objects.select_related("assigned_driver"))
    active_vehicles = [vehicle for vehicle in vehicles if vehicle.status == Vehicle.Status.ACTIVE]
    open_maintenance = MaintenanceRecord.objects.filter(date_returned__isnull=True)
    fuel = FuelTransaction.objects.filter(refuelling_date__range=(start, end))
    deliveries = DeliveryRecord.objects.filter(delivery_date__range=(start, end))
    maintenance = MaintenanceRecord.objects.filter(date_sent_to_garage__range=(start, end))
    mileage_total, mileage_by_vehicle, incomplete, negative, not_recorded = _mileage_total(active_vehicles, start, end)
    fuel_litres = fuel.aggregate(total=Sum("fuel_quantity_litres"))["total"] or Decimal("0")
    fuel_spend = fuel.aggregate(total=Sum("amount_paid"))["total"] or Decimal("0")
    delivery_values = deliveries.aggregate(total=Sum("total_delivery_value"))["total"] or Decimal("0")
    delivery_count = deliveries.aggregate(total=Sum("number_of_deliveries"))["total"] or 0
    return_count = deliveries.aggregate(total=Sum("number_of_returns"))["total"] or 0
    quantity = deliveries.aggregate(total=Sum("total_quantity_delivered"))["total"] or Decimal("0")
    maintenance_spend = maintenance.aggregate(total=Sum("amount_spent"))["total"] or Decimal("0")
    maintenance_days = sum(record.duration_days for record in maintenance)
    maintenance_average = round(maintenance_days / maintenance.count(), 1) if maintenance.exists() else 0
    avg_fuel_price = round(fuel_spend / fuel_litres, 2) if fuel_litres else Decimal("0")
    efficiency = efficiency_by_vehicle(start, end)
    fuel_by_vehicle = list(fuel.values("vehicle__registration_number").annotate(total=Sum("amount_paid")).order_by("-total"))
    maintenance_by_vehicle = list(maintenance.values("vehicle__registration_number").annotate(total=Sum("amount_spent")).order_by("-total"))
    delivery_by_vehicle = list(deliveries.values("vehicle__registration_number").annotate(total=Sum("total_delivery_value"), deliveries=Sum("number_of_deliveries")).order_by("-total"))
    trend = []
    cursor = start
    while cursor <= end:
        day_mileage = sum(MileageRecord.daily_distance(vehicle, cursor) or 0 for vehicle in active_vehicles)
        trend.append({
            "date": cursor.isoformat(),
            "mileage": day_mileage,
            "fuel": float(fuel.filter(refuelling_date=cursor).aggregate(total=Sum("amount_paid"))["total"] or 0),
            "delivery_value": float(deliveries.filter(delivery_date=cursor).aggregate(total=Sum("total_delivery_value"))["total"] or 0),
            "maintenance": float(maintenance.filter(date_sent_to_garage=cursor).aggregate(total=Sum("amount_spent"))["total"] or 0),
        })
        cursor += timedelta(days=1)
    return {
        "vehicles": vehicles,
        "active_vehicles": active_vehicles,
        "fleet": {"total": len(vehicles), "active": len(active_vehicles), "inactive": sum(v.status == Vehicle.Status.INACTIVE for v in vehicles), "maintenance": open_maintenance.count(), "incomplete_mileage": len(incomplete)},
        "mileage": {"total": mileage_total, "average": round(mileage_total / len(active_vehicles), 1) if active_vehicles else 0, "by_vehicle": mileage_by_vehicle, "incomplete": incomplete, "negative": negative, "not_recorded": not_recorded},
        "fuel": {"litres": fuel_litres, "spend": fuel_spend, "average_price": avg_fuel_price, "transactions": fuel.count(), "by_vehicle": fuel_by_vehicle, "efficiency": efficiency, "cost_per_km": fuel_spend / Decimal(mileage_total) if mileage_total > 0 else None},
        "deliveries": {"count": delivery_count, "returns": return_count, "quantity": quantity, "value": delivery_values, "return_rate": round(return_count / delivery_count * 100, 1) if delivery_count else 0, "by_vehicle": delivery_by_vehicle},
        "maintenance": {"spend": maintenance_spend, "incidents": maintenance.count(), "average_duration": maintenance_average, "open": open_maintenance.count(), "by_vehicle": maintenance_by_vehicle},
        "trend": trend,
    }


def management_alerts(data):
    configuration = SystemConfiguration.get_solo()
    alerts = []
    for item in data["mileage"]["negative"]:
        alerts.append({"level": "danger", "title": "Inconsistent mileage", "message": f"{item['vehicle']} has a negative daily distance ({item['distance']} km) on {item['date']}. Investigate the readings."})
    for item in data["mileage"]["incomplete"][:10]:
        alerts.append({"level": "warning", "title": "Incomplete mileage", "message": f"{item['vehicle']} is missing a morning or evening reading for {item['date']}."})
    if data["mileage"]["not_recorded"]:
        alerts.append({"level": "warning", "title": "No movement submitted", "message": f"No mileage record was submitted for {', '.join(data['mileage']['not_recorded'][:10])} during the selected period."})
    if data["deliveries"]["return_rate"] > configuration.high_return_percentage:
        alerts.append({"level": "warning", "title": "High return proportion", "message": f"Returns are {data['deliveries']['return_rate']}% of deliveries in the selected period; management should investigate causes."})
    if data["maintenance"]["average_duration"] > configuration.maintenance_duration_days:
        alerts.append({"level": "warning", "title": "Extended maintenance downtime", "message": f"Average maintenance duration is {data['maintenance']['average_duration']} days, above the configured {configuration.maintenance_duration_days}-day review threshold."})
    if data["maintenance"]["spend"] > 0:
        alerts.append({"level": "info", "title": "Maintenance expenditure tracked", "message": f"KSh {data['maintenance']['spend']:,.2f} is recorded for maintenance in the selected period."})
    alerts.extend(sync_fuel_anomaly_alerts())
    return alerts
