import csv
from datetime import date
from decimal import Decimal, InvalidOperation
from io import TextIOWrapper

from django.core.exceptions import ValidationError
from django.db import transaction
from deliveries.models import DeliveryRecord
from fuel.models import FuelTransaction
from personnel.models import StaffMember
from vehicles.models import Vehicle


REQUIRED_HEADERS = {
    "vehicles": {"registration_number", "vehicle_type", "work_type"},
    "personnel": {"full_name", "operational_role"},
    "fuel": {"refuelling_date", "registration_number", "fuel_quantity_litres", "amount_paid"},
    "deliveries": {"delivery_date", "registration_number", "number_of_deliveries", "number_of_returns", "total_quantity_delivered", "total_delivery_value"},
}


def rows_from_upload(uploaded_file):
    if uploaded_file.name.lower().endswith(".csv"):
        return list(csv.DictReader(TextIOWrapper(uploaded_file.file, encoding="utf-8-sig")))
    from openpyxl import load_workbook

    workbook = load_workbook(uploaded_file, read_only=True, data_only=True)
    sheet = workbook.active
    values = list(sheet.values)
    headers = [str(value).strip() if value is not None else "" for value in values[0]]
    return [dict(zip(headers, row)) for row in values[1:] if any(value is not None for value in row)]


def parse_date(value):
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value).strip())


def validate_and_import(uploaded_file, import_type, user):
    rows = rows_from_upload(uploaded_file)
    errors = []
    if not rows:
        return 0, 0, ["The file contains no data rows."]
    missing = REQUIRED_HEADERS[import_type] - set(rows[0].keys())
    if missing:
        return len(rows), 0, [f"Missing required columns: {', '.join(sorted(missing))}"]
    valid_rows = []
    for index, row in enumerate(rows, start=2):
        try:
            if import_type == "vehicles":
                vehicle = Vehicle(registration_number=str(row["registration_number"]).strip(), vehicle_type=row["vehicle_type"], work_type=row["work_type"], remarks=row.get("remarks", "") or "")
                vehicle.full_clean()
                if Vehicle.objects.filter(registration_number=vehicle.registration_number).exists():
                    raise ValueError("registration number already exists")
                valid_rows.append(vehicle)
            elif import_type == "personnel":
                staff = StaffMember(full_name=str(row["full_name"]).strip(), staff_identifier=row.get("staff_identifier") or None, operational_role=row["operational_role"], contact_information=row.get("contact_information", "") or "")
                staff.full_clean()
                valid_rows.append(staff)
            elif import_type == "fuel":
                vehicle = Vehicle.objects.get(registration_number=str(row["registration_number"]).strip())
                transaction_record = FuelTransaction(refuelling_date=parse_date(row["refuelling_date"]), vehicle=vehicle, fuel_quantity_litres=Decimal(str(row["fuel_quantity_litres"])), amount_paid=Decimal(str(row["amount_paid"])), odometer_reading=int(row["odometer_reading"]) if row.get("odometer_reading") not in (None, "") else None, recorded_by=user)
                transaction_record.full_clean()
                valid_rows.append(transaction_record)
            else:
                vehicle = Vehicle.objects.get(registration_number=str(row["registration_number"]).strip())
                record = DeliveryRecord(delivery_date=parse_date(row["delivery_date"]), vehicle=vehicle, number_of_deliveries=int(row["number_of_deliveries"]), number_of_returns=int(row["number_of_returns"]), total_quantity_delivered=Decimal(str(row["total_quantity_delivered"])), total_delivery_value=Decimal(str(row["total_delivery_value"])), shops_delivered=row.get("shops_delivered", "") or "", recorded_by=user)
                record.full_clean()
                valid_rows.append(record)
        except (ValueError, TypeError, InvalidOperation, KeyError, ValidationError, Vehicle.DoesNotExist, StaffMember.DoesNotExist) as exc:
            errors.append(f"Row {index}: {exc}")
    if errors:
        return len(rows), 0, errors
    with transaction.atomic():
        for item in valid_rows:
            item.save()
    return len(rows), len(valid_rows), []
