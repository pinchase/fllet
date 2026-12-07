import csv
import re
from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation
from io import TextIOWrapper

from django.core.exceptions import ValidationError
from django.db import transaction
from deliveries.models import DeliveryRecord
from fuel.models import FuelTransaction
from mileage.models import MileageRecord
from personnel.models import StaffMember
from vehicles.models import Vehicle


REQUIRED_HEADERS = {
    "vehicles": {"registration_number", "vehicle_type", "work_type"},
    "personnel": {"full_name", "operational_role"},
    "fuel": {"refuelling_date", "registration_number", "fuel_quantity_litres", "amount_paid"},
    "deliveries": {"delivery_date", "registration_number", "number_of_deliveries", "number_of_returns", "total_quantity_delivered", "total_delivery_value"},
    # One row is one completed van trip; the importer creates its morning and
    # evening mileage records. Time and driver columns are optional.
    "mileage": {"recording_date", "registration_number", "opening_odometer", "closing_odometer"},
}

HEADER_ALIASES = {
    "plate": "registration_number", "plate_no": "registration_number",
    "number_plate": "registration_number", "vehicle_registration": "registration_number",
    "date": "recording_date", "trip_date": "recording_date",
    "open_odo": "opening_odometer", "open_odometer": "opening_odometer",
    "opening_odo": "opening_odometer", "opening_reading": "opening_odometer",
    "close_odo": "closing_odometer", "closed_odometer": "closing_odometer",
    "closing_odo": "closing_odometer", "closing_reading": "closing_odometer",
    "open_time": "opening_time", "close_time": "closing_time",
    "driver1": "driver_1", "driver_2_name": "driver_2", "driver2": "driver_2",
}


def _header(value):
    key = re.sub(r"[^a-z0-9]+", "_", str(value or "").strip().lower()).strip("_")
    return HEADER_ALIASES.get(key, key)


def rows_from_upload(uploaded_file):
    if uploaded_file.name.lower().endswith(".csv"):
        uploaded_file.seek(0)
        text = TextIOWrapper(uploaded_file.file, encoding="utf-8-sig", newline="")
        try:
            raw_rows = list(csv.reader(text))
        finally:
            # Keep the Django upload stream available to the caller.
            text.detach()
    else:
        from openpyxl import load_workbook

        uploaded_file.seek(0)
        workbook = load_workbook(uploaded_file, read_only=True, data_only=True)
        try:
            raw_rows = list(workbook.active.values)
        finally:
            workbook.close()
    if not raw_rows:
        return []
    headers = [_header(value) for value in raw_rows[0]]
    return [
        {header: value for header, value in zip(headers, row) if header}
        for row in raw_rows[1:]
        if any(value not in (None, "") for value in row)
    ]


def parse_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            pass
    raise ValueError("Enter a valid date (dd/mm/yyyy or yyyy-mm-dd).")


def _parse_time(value):
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value.time().replace(second=0, microsecond=0)
    if isinstance(value, time):
        return value.replace(second=0, microsecond=0)
    if isinstance(value, (int, float)):
        minutes = round(float(value) * 24 * 60)
        return time((minutes // 60) % 24, minutes % 60)
    text = str(value).strip()
    for fmt in ("%H:%M", "%H:%M:%S", "%I:%M %p"):
        try:
            return datetime.strptime(text, fmt).time()
        except ValueError:
            pass
    raise ValueError(f"Invalid time '{text}'. Use HH:MM.")


def _required_text(row, key):
    value = row.get(key)
    if value is None or not str(value).strip():
        raise ValueError(f"{key.replace('_', ' ').capitalize()} is required.")
    return str(value).strip()


def validate_and_import(uploaded_file, import_type, user):
    if import_type not in REQUIRED_HEADERS:
        return 0, 0, [f"Unsupported import type: {import_type}"]
    rows = rows_from_upload(uploaded_file)
    errors = []
    if not rows:
        return 0, 0, ["The file contains no data rows."]
    missing = REQUIRED_HEADERS[import_type] - set(rows[0].keys())
    if missing:
        return len(rows), 0, [f"Missing required columns: {', '.join(sorted(missing))}"]

    valid_rows = []
    mileage_keys = set()
    for index, row in enumerate(rows, start=2):
        try:
            if import_type == "vehicles":
                vehicle = Vehicle(registration_number=_required_text(row, "registration_number"), vehicle_type=row["vehicle_type"], work_type=row["work_type"], remarks=row.get("remarks", "") or "")
                vehicle.full_clean()
                if Vehicle.objects.filter(registration_number=vehicle.registration_number).exists():
                    raise ValueError("registration number already exists")
                valid_rows.append(vehicle)
            elif import_type == "personnel":
                staff = StaffMember(full_name=_required_text(row, "full_name"), staff_identifier=row.get("staff_identifier") or None, operational_role=row["operational_role"], contact_information=row.get("contact_information", "") or "")
                staff.full_clean()
                valid_rows.append(staff)
            elif import_type == "fuel":
                vehicle = Vehicle.objects.get(registration_number=_required_text(row, "registration_number"))
                transaction_record = FuelTransaction(refuelling_date=parse_date(row["refuelling_date"]), vehicle=vehicle, fuel_quantity_litres=Decimal(str(row["fuel_quantity_litres"])), amount_paid=Decimal(str(row["amount_paid"])), odometer_reading=int(row["odometer_reading"]) if row.get("odometer_reading") not in (None, "") else None, recorded_by=user)
                transaction_record.full_clean()
                valid_rows.append(transaction_record)
            elif import_type == "deliveries":
                vehicle = Vehicle.objects.get(registration_number=_required_text(row, "registration_number"))
                record = DeliveryRecord(delivery_date=parse_date(row["delivery_date"]), vehicle=vehicle, number_of_deliveries=int(row["number_of_deliveries"]), number_of_returns=int(row["number_of_returns"]), total_quantity_delivered=Decimal(str(row["total_quantity_delivered"])), total_delivery_value=Decimal(str(row["total_delivery_value"])), shops_delivered=row.get("shops_delivered", "") or "", recorded_by=user)
                record.full_clean()
                valid_rows.append(record)
            else:
                vehicle = Vehicle.objects.get(registration_number=_required_text(row, "registration_number"))
                recording_date = parse_date(row["recording_date"])
                opening = int(row["opening_odometer"])
                closing = int(row["closing_odometer"])
                if opening < 0 or closing < opening:
                    raise ValueError("Closing odometer must be greater than or equal to the non-negative opening odometer.")
                opening_time = _parse_time(row.get("opening_time"))
                closing_time = _parse_time(row.get("closing_time"))
                drivers = []
                for driver_key in ("driver_1", "driver_2"):
                    name = row.get(driver_key)
                    if name not in (None, ""):
                        drivers.append(StaffMember.objects.get(full_name__iexact=str(name).strip()))
                if len(drivers) == 2 and drivers[0].pk == drivers[1].pk:
                    raise ValueError("Driver 2 cannot be the same as Driver 1.")
                note = "Additional driver: " + drivers[1].full_name if len(drivers) == 2 else ""
                for session, reading, movement_time, operator in (
                    (MileageRecord.Session.MORNING, opening, opening_time, drivers[0] if drivers else None),
                    (MileageRecord.Session.EVENING, closing, closing_time, drivers[0] if drivers else None),
                ):
                    key = (vehicle.pk, recording_date, session)
                    if key in mileage_keys or MileageRecord.objects.filter(vehicle=vehicle, recording_date=recording_date, session=session).exists():
                        raise ValueError(f"A {session} mileage record already exists for this vehicle and date.")
                    mileage_keys.add(key)
                    record = MileageRecord(vehicle=vehicle, recording_date=recording_date, session=session, odometer_reading=reading, movement_time=movement_time, actual_operator=operator, recorded_by=user, remarks=note)
                    record.full_clean()
                    valid_rows.append(record)
        except (ValueError, TypeError, InvalidOperation, KeyError, ValidationError, Vehicle.DoesNotExist, StaffMember.DoesNotExist) as exc:
            errors.append(f"Row {index}: {exc}")
    if errors:
        return len(rows), 0, errors
    try:
        with transaction.atomic():
            for item in valid_rows:
                item.save()
    except Exception as exc:
        return len(rows), 0, [f"Import could not be saved: {exc}"]
    return len(rows), len(rows), []
