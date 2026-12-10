import csv
from collections import defaultdict
from io import BytesIO, StringIO

from django.db.models import Sum
from django.http import HttpResponse
from deliveries.models import DeliveryRecord
from fuel.analytics import efficiency_by_driver, efficiency_by_vehicle, update_fuel_anomalies
from fuel.models import FuelTransaction
from maintenance.models import MaintenanceRecord
from mileage.models import MileageRecord
from vehicles.models import Vehicle


REPORTS = {
    "movement": ("Daily Vehicle Movement Report", ["Date", "Vehicle", "Session", "Odometer", "Status"]),
    "mileage": ("Daily Mileage Report", ["Date", "Vehicle", "Session", "Odometer", "Status"]),
    "fuel": ("Fuel Purchase Report", ["Date", "Vehicle", "Fuel station", "Driver 1", "Driver 2", "Litres", "Amount (KSh)", "Cost/Litre"]),
    "fuel_expenditure": ("Fuel Expenditure Report", ["Date", "Vehicle", "Fuel station", "Driver 1", "Driver 2", "Litres", "Amount (KSh)", "Cost/Litre"]),
    "fuel_efficiency": ("Fuel Efficiency & Cost Report", ["Scope", "Vehicle", "Driver", "Kilometres", "Litres", "Km/L", "Cost/Km"]),
    "fuel_anomalies": ("Fuel Anomaly Report", ["Date", "Vehicle", "Fuel station", "Operator", "Litres", "Tank capacity", "Reason"]),
    "deliveries": ("Daily Delivery Report", ["Date", "Vehicle", "Driver", "Deliveries", "Returns", "Quantity", "Value (KSh)"]),
    "monthly_delivery": (
        "Monthly Delivery Performance Report",
        ["Date", "Vehicle", "Driver", "Deliveries", "Returns", "Quantity", "Value (KSh)"],
    ),
    "maintenance": ("Vehicle Maintenance Report", ["Vehicle", "Chassis", "Service type", "Driver 1", "Driver 2", "Provider", "Sent to garage", "Returned", "Previous service", "Duration days", "Amount (KSh)", "Repair"]),
    "maintenance_expenditure": (
        "Maintenance Expenditure Report",
        ["Vehicle", "Chassis", "Service type", "Driver 1", "Driver 2", "Provider", "Sent to garage", "Returned", "Previous service", "Duration days", "Amount (KSh)", "Repair"],
    ),
    "performance": (
        "Vehicle Performance Comparison",
        ["Vehicle", "Kilometres", "Fuel spend (KSh)", "Delivery value (KSh)", "Maintenance spend (KSh)"],
    ),
    "monthly_fleet": ("Monthly Fleet Operations Report", ["Period", "Fuel spend (KSh)", "Delivery value (KSh)", "Maintenance spend (KSh)"]),
}


def report_rows(kind, start=None, end=None, vehicle_id=None, driver_id=None):
    base_kind = {
        "movement": "mileage",
        "fuel_expenditure": "fuel",
        "monthly_delivery": "deliveries",
        "maintenance_expenditure": "maintenance",
    }.get(kind, kind)
    if base_kind == "mileage":
        records = MileageRecord.objects.select_related("vehicle").order_by("recording_date", "vehicle__registration_number")
        if start:
            records = records.filter(recording_date__gte=start)
        if end:
            records = records.filter(recording_date__lte=end)
        if vehicle_id:
            records = records.filter(vehicle_id=vehicle_id)
        return [
            [
                r.recording_date,
                r.vehicle.registration_number,
                r.get_session_display(),
                r.odometer_reading or "",
                r.get_reading_status_display(),
            ]
            for r in records
        ]
    if base_kind == "fuel":
        records = FuelTransaction.objects.select_related("vehicle", "actual_operator", "additional_operator").order_by("refuelling_date")
        if start:
            records = records.filter(refuelling_date__gte=start)
        if end:
            records = records.filter(refuelling_date__lte=end)
        if vehicle_id:
            records = records.filter(vehicle_id=vehicle_id)
        return [
            [r.refuelling_date, r.vehicle.registration_number, r.fuel_station, r.actual_operator.full_name if r.actual_operator else "", r.additional_operator.full_name if r.additional_operator else "", r.fuel_quantity_litres, r.amount_paid, r.cost_per_litre] for r in records
        ]
    if base_kind == "fuel_efficiency":
        rows = []
        for item in efficiency_by_vehicle(start, end):
            if vehicle_id and str(item["vehicle_id"]) != str(vehicle_id):
                continue
            rows.append(["Vehicle", item["vehicle"], "", item["kilometres"], item["litres"], item["km_per_litre"], item["cost_per_km"]])
        for item in efficiency_by_driver(start, end):
            if driver_id and str(item["driver_id"]) != str(driver_id):
                continue
            rows.append(["Driver", "", item["driver"], item["kilometres"], item["litres"], item["km_per_litre"], item["cost_per_km"]])
        return rows
    if base_kind == "fuel_anomalies":
        update_fuel_anomalies()
        records = (
            FuelTransaction.objects.filter(is_anomalous=True).select_related("vehicle", "actual_operator", "additional_operator").order_by("-refuelling_date")
        )
        if start:
            records = records.filter(refuelling_date__gte=start)
        if end:
            records = records.filter(refuelling_date__lte=end)
        if vehicle_id:
            records = records.filter(vehicle_id=vehicle_id)
        if driver_id:
            records = records.filter(actual_operator_id=driver_id)
        return [
            [
                r.refuelling_date,
                r.vehicle.registration_number,
                r.fuel_station,
                r.actual_operator.full_name if r.actual_operator else "",
                r.fuel_quantity_litres,
                r.vehicle.tank_capacity_litres or "",
                r.anomaly_reason,
            ]
            for r in records
        ]
    if base_kind == "deliveries":
        records = DeliveryRecord.objects.select_related("vehicle", "actual_driver").order_by("delivery_date")
        if start:
            records = records.filter(delivery_date__gte=start)
        if end:
            records = records.filter(delivery_date__lte=end)
        if vehicle_id:
            records = records.filter(vehicle_id=vehicle_id)
        return [
            [
                r.delivery_date,
                r.vehicle.registration_number,
                r.actual_driver.full_name if r.actual_driver else "",
                r.number_of_deliveries,
                r.number_of_returns,
                r.total_quantity_delivered,
                r.total_delivery_value,
            ]
            for r in records
        ]
    if base_kind == "maintenance":
        records = MaintenanceRecord.objects.select_related("vehicle", "actual_operator", "additional_operator").order_by("date_sent_to_garage")
        if start:
            records = records.filter(date_sent_to_garage__gte=start)
        if end:
            records = records.filter(date_sent_to_garage__lte=end)
        if vehicle_id:
            records = records.filter(vehicle_id=vehicle_id)
        return [
            [
                r.vehicle.registration_number,
                r.vehicle.chassis_number or "",
                r.get_service_type_display(),
                r.actual_operator.full_name if r.actual_operator else "",
                r.additional_operator.full_name if r.additional_operator else "",
                r.garage_service_provider,
                r.date_sent_to_garage,
                r.date_returned or "Open",
                r.previous_service_date or "",
                r.duration_days,
                r.amount_spent,
                r.nature_of_repair,
            ]
            for r in records
        ]
    if base_kind == "performance":
        vehicles = Vehicle.objects.all()
        if vehicle_id:
            vehicles = vehicles.filter(pk=vehicle_id)
        rows = []
        for vehicle in vehicles:
            mileage_dates = MileageRecord.objects.filter(vehicle=vehicle).values_list("recording_date", flat=True).distinct()
            if start:
                mileage_dates = mileage_dates.filter(recording_date__gte=start)
            if end:
                mileage_dates = mileage_dates.filter(recording_date__lte=end)
            kilometres = sum(MileageRecord.daily_distance(vehicle, day) or 0 for day in mileage_dates)
            fuel_spend = (
                FuelTransaction.objects.filter(
                    vehicle=vehicle, **({"refuelling_date__gte": start} if start else {}), **({"refuelling_date__lte": end} if end else {})
                ).aggregate(total=Sum("amount_paid"))["total"]
                or 0
            )
            delivery_value = (
                DeliveryRecord.objects.filter(
                    vehicle=vehicle, **({"delivery_date__gte": start} if start else {}), **({"delivery_date__lte": end} if end else {})
                ).aggregate(total=Sum("total_delivery_value"))["total"]
                or 0
            )
            maintenance_spend = (
                MaintenanceRecord.objects.filter(
                    vehicle=vehicle,
                    **({"date_sent_to_garage__gte": start} if start else {}),
                    **({"date_sent_to_garage__lte": end} if end else {}),
                ).aggregate(total=Sum("amount_spent"))["total"]
                or 0
            )
            cost_per_km = fuel_spend / kilometres if kilometres > 0 else None
            rows.append([vehicle.registration_number, kilometres, fuel_spend, delivery_value, maintenance_spend, cost_per_km])
        return rows
    if base_kind == "monthly_fleet":
        monthly = defaultdict(lambda: [0, 0, 0])
        fuel_dates = FuelTransaction.objects.values_list("refuelling_date", flat=True)
        delivery_dates = DeliveryRecord.objects.values_list("delivery_date", flat=True)
        maintenance_dates = MaintenanceRecord.objects.values_list("date_sent_to_garage", flat=True)
        dates = [*fuel_dates, *delivery_dates, *maintenance_dates]
        if not dates:
            return []
        start = start or min(dates)
        end = end or max(dates)
        for item in FuelTransaction.objects.filter(refuelling_date__range=(start, end)):
            monthly[item.refuelling_date.strftime("%Y-%m")][0] += item.amount_paid
        for item in DeliveryRecord.objects.filter(delivery_date__range=(start, end)):
            monthly[item.delivery_date.strftime("%Y-%m")][1] += item.total_delivery_value
        for item in MaintenanceRecord.objects.filter(date_sent_to_garage__range=(start, end)):
            monthly[item.date_sent_to_garage.strftime("%Y-%m")][2] += item.amount_spent
        return [[period, *values] for period, values in sorted(monthly.items())]
    return []


def export_response(kind, rows, as_xlsx=False):
    title, headers = REPORTS[kind]
    if as_xlsx:
        from openpyxl import Workbook

        workbook = Workbook()
        sheet = workbook.active
        sheet.title = title[:31]
        sheet.append(headers)
        for row in rows:
            sheet.append(row)
        stream = BytesIO()
        workbook.save(stream)
        response = HttpResponse(stream.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        response["Content-Disposition"] = f'attachment; filename="{kind}-report.xlsx"'
        return response
    stream = StringIO()
    writer = csv.writer(stream)
    writer.writerow(headers)
    writer.writerows(rows)
    response = HttpResponse(stream.getvalue(), content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="{kind}-report.csv"'
    return response
