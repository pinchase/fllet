from collections import defaultdict
from decimal import Decimal
from io import BytesIO

from django.core.exceptions import ValidationError
from django.db import transaction

from audit.services import record_change
from fuel.models import FuelTransaction
from mileage.models import MileageRecord
from maintenance.models import MaintenanceRecord
from personnel.models import StaffMember
from vehicles.models import Vehicle, VehicleAssignment

from .services import _choice_value, _header, _integer, _number, _parse_time, _required_text, parse_date


REQUIRED_SHEETS = {"Lists", "VanLog", "Maintenance"}
LEGACY_VEHICLE_TYPES = {
    "truck": Vehicle.VehicleType.LORRY,
    "lorry": Vehicle.VehicleType.LORRY,
    "probox": Vehicle.VehicleType.CAR,
    "car": Vehicle.VehicleType.CAR,
    "van": Vehicle.VehicleType.VAN,
    "motorcycle": Vehicle.VehicleType.MOTORBIKE,
    "motorbike": Vehicle.VehicleType.MOTORBIKE,
}


def _open_workbook(uploaded_file):
    from openpyxl import load_workbook

    uploaded_file.seek(0)
    workbook_bytes = BytesIO(uploaded_file.read())
    return load_workbook(workbook_bytes, read_only=True, data_only=True, keep_vba=uploaded_file.name.lower().endswith(".xlsm"))


def _sheet_rows(workbook, sheet_name):
    worksheet = workbook[sheet_name]
    raw_rows = list(worksheet.values)
    if not raw_rows:
        return []
    if sheet_name == "Lists":
        headers = ["registration_number", "chassis_number", "vehicle_type", "driver_name", "work_type"]
    else:
        headers = [_header(value) for value in raw_rows[0]]
    return [
        {**{header: value for header, value in zip(headers, row) if header}, "__source_row__": index}
        for index, row in enumerate(raw_rows[1:], start=2)
        if any(value not in (None, "") for value in row)
    ]


def legacy_workbook_rows(uploaded_file):
    workbook = _open_workbook(uploaded_file)
    try:
        missing = REQUIRED_SHEETS - set(workbook.sheetnames)
        if missing:
            return {}, [f"Workbook is missing required sheet(s): {', '.join(sorted(missing))}."]
        return {name: _sheet_rows(workbook, name) for name in REQUIRED_SHEETS}, []
    finally:
        workbook.close()


def legacy_preview_rows(uploaded_file, limit=50):
    sheets, errors = legacy_workbook_rows(uploaded_file)
    preview = []
    for sheet_name in ("VanLog", "Maintenance"):
        for row in sheets.get(sheet_name, []):
            cells = {key: value for key, value in row.items() if not key.startswith("__")}
            preview.append({"source_sheet": sheet_name, "source_row": row["__source_row__"], "cells": cells})
            if len(preview) >= limit:
                return preview, errors
    return preview, errors


def _optional_integer(value):
    if value in (None, ""):
        return None
    return _integer(value)


def _legacy_type(value):
    text = str(value or "").strip().casefold()
    if text in LEGACY_VEHICLE_TYPES:
        return LEGACY_VEHICLE_TYPES[text]
    raise ValueError(f"Vehicle type '{value}' is not supported. Use Truck, Probox, Van, Motorcycle, or an app vehicle type.")


def validate_vans_dispatch(uploaded_file, user, *, commit=True):
    sheets, workbook_errors = legacy_workbook_rows(uploaded_file)
    total_rows = sum(len(sheets.get(name, [])) for name in ("VanLog", "Maintenance"))
    if workbook_errors:
        return total_rows, 0, workbook_errors
    errors = []
    staff_cache = {}
    vehicle_cache = {}
    new_staff = []
    new_vehicles = []
    staged_records = []
    vanlog_groups = defaultdict(list)
    seen_fuel_keys = set()
    seen_maintenance_keys = set()

    def get_staff(name, source):
        text = str(name or "").strip()
        if not text:
            return None
        key = text.casefold()
        if key in staff_cache:
            return staff_cache[key]
        staff = StaffMember.objects.filter(full_name__iexact=text).first()
        if staff is None:
            staff = StaffMember(full_name=text, operational_role=StaffMember.Role.DELIVERY, notes=f"Created from Vans Dispatch {source} import.")
            new_staff.append(staff)
        staff_cache[key] = staff
        return staff

    def get_vehicle(row):
        registration = _required_text(row, "registration_number")
        key = registration.casefold()
        if key in vehicle_cache:
            return vehicle_cache[key]
        existing = Vehicle.objects.filter(registration_number__iexact=registration).first()
        driver = get_staff(row.get("driver_name"), "Lists")
        if existing:
            chassis = str(row.get("chassis_number") or "").strip()
            if chassis and existing.chassis_number and existing.chassis_number.casefold() != chassis.casefold():
                raise ValueError(f"Chassis number for {registration} does not match the vehicle register.")
            vehicle_cache[key] = existing
            return existing
        vehicle_type = _legacy_type(row.get("vehicle_type"))
        work_type = _choice_value(row.get("work_type") or Vehicle.WorkType.BOTH, Vehicle.WorkType.choices, "Work type")
        chassis = str(row.get("chassis_number") or "").strip() or None
        vehicle = Vehicle(registration_number=registration, chassis_number=chassis, vehicle_type=vehicle_type, work_type=work_type, assigned_driver=driver, remarks="Created from Vans Dispatch workbook; work type defaults to Both when not supplied.")
        new_vehicles.append(vehicle)
        vehicle_cache[key] = vehicle
        return vehicle

    for row in sheets["Lists"]:
        try:
            if not str(row.get("registration_number") or "").strip():
                # The source workbook also contains driver-only list rows.
                # Keep those people in the personnel register without
                # treating the row as an incomplete vehicle definition.
                get_staff(row.get("driver_name"), "Lists")
                continue
            get_vehicle(row)
        except (ValueError, TypeError, ValidationError) as exc:
            errors.append(f"Lists row {row['__source_row__']}: {exc}")

    for row in sheets["VanLog"]:
        source_row = row["__source_row__"]
        try:
            registration = _required_text(row, "registration_number")
            vehicle = vehicle_cache.get(registration.casefold())
            if vehicle is None:
                raise ValueError(f"{registration} is not present in the Lists sheet.")
            recording_date = parse_date(row.get("recording_date"))
            opening = _optional_integer(row.get("opening_odometer"))
            closing = _optional_integer(row.get("closing_odometer"))
            if opening is None and closing is None:
                raise ValueError("Opening or closing odometer is required.")
            if opening is not None and opening < 0 or closing is not None and closing < 0:
                raise ValueError("Odometer readings cannot be negative.")
            if opening is not None and closing is not None and closing < opening:
                raise ValueError("Closing odometer cannot be lower than opening odometer.")
            driver_1 = get_staff(row.get("driver_1"), "VanLog")
            driver_2 = get_staff(row.get("driver_2"), "VanLog")
            if driver_1 and driver_2 and driver_1.full_name.casefold() == driver_2.full_name.casefold():
                raise ValueError("Driver 2 cannot be the same as Driver 1.")
            vanlog_groups[(vehicle.registration_number.casefold(), recording_date)].append({"row": row, "vehicle": vehicle, "opening": opening, "closing": closing, "driver_1": driver_1, "driver_2": driver_2})
        except (ValueError, TypeError, ValidationError) as exc:
            errors.append(f"VanLog row {source_row}: {exc}")

    for (vehicle_key, recording_date), group in vanlog_groups.items():
        vehicle = group[0]["vehicle"]
        source_ids = ", ".join(str(item["row"].get("entry_id") or item["row"]["__source_row__"]) for item in group)
        first = next((item for item in group if item["opening"] is not None), None)
        last = next((item for item in reversed(group) if item["closing"] is not None), None)
        if first is None:
            errors.append(f"VanLog {vehicle.registration_number} on {recording_date}: no opening odometer is available.")
            continue
        opening = first["opening"]
        closing = last["closing"] if last else None
        if closing is not None and closing < opening:
            errors.append(f"VanLog {vehicle.registration_number} on {recording_date}: final closing odometer is lower than the first opening odometer.")
            continue
        operator = first["driver_1"] or first["driver_2"]
        remark = f"Imported from Vans Dispatch VanLog; {len(group)} source trip(s); source rows {source_ids}."
        if len(group) > 1:
            remark += " Same-day trips consolidated to the first opening and final closing odometer."
        if closing is None:
            remark += " Closing reading was unavailable in the source row."
        opening_time = _parse_time(first["row"].get("opening_time"))
        closing_time = _parse_time(last["row"].get("closing_time")) if last else None
        existing_morning = vehicle.pk and MileageRecord.objects.filter(
            vehicle=vehicle,
            recording_date=recording_date,
            session=MileageRecord.Session.MORNING,
        ).exists()
        if existing_morning:
            errors.append(f"VanLog {vehicle.registration_number} on {recording_date}: morning mileage already exists.")
        else:
            staged_records.append(MileageRecord(vehicle=vehicle, recording_date=recording_date, session=MileageRecord.Session.MORNING, odometer_reading=opening, movement_time=opening_time, actual_operator=operator, recorded_by=user, remarks=remark))
        if closing is not None:
            existing_evening = vehicle.pk and MileageRecord.objects.filter(
                vehicle=vehicle,
                recording_date=recording_date,
                session=MileageRecord.Session.EVENING,
            ).exists()
            if existing_evening:
                errors.append(f"VanLog {vehicle.registration_number} on {recording_date}: evening mileage already exists.")
            else:
                staged_records.append(MileageRecord(vehicle=vehicle, recording_date=recording_date, session=MileageRecord.Session.EVENING, odometer_reading=closing, movement_time=closing_time, actual_operator=operator, recorded_by=user, remarks=remark))

    for row in sheets["Maintenance"]:
        source_row = row["__source_row__"]
        try:
            vehicle = vehicle_cache.get(_required_text(row, "registration_number").casefold())
            if vehicle is None:
                raise ValueError("Vehicle is not present in the Lists sheet.")
            service_type = str(row.get("service_type") or "").strip().casefold()
            service_date = parse_date(row.get("service_date"))
            driver_1 = get_staff(row.get("driver_1"), "Maintenance")
            driver_2 = get_staff(row.get("driver_2"), "Maintenance")
            if driver_1 and driver_2 and driver_1.full_name.casefold() == driver_2.full_name.casefold():
                raise ValueError("Driver 2 cannot be the same as Driver 1.")
            odometer = _optional_integer(row.get("odometer_reading"))
            previous_odometer = _optional_integer(row.get("previous_odometer"))
            provider = str(row.get("provider") or "").strip()
            if service_type == "refueling":
                litres = _number(row.get("fuel_quantity_litres"))
                amount = _number(row.get("amount_paid"))
                if litres <= 0 or amount <= 0:
                    raise ValueError("Refueling litres and amount paid must both be greater than zero.")
                key = (vehicle.registration_number.casefold(), service_date, litres, amount, odometer)
                existing_fuel = vehicle.pk and FuelTransaction.objects.filter(
                    vehicle=vehicle,
                    refuelling_date=service_date,
                    fuel_quantity_litres=litres,
                    amount_paid=amount,
                    odometer_reading=odometer,
                ).exists()
                if key in seen_fuel_keys or existing_fuel:
                    raise ValueError("This refueling transaction already exists or is repeated in the workbook.")
                seen_fuel_keys.add(key)
                staged_records.append(FuelTransaction(refuelling_date=service_date, vehicle=vehicle, fuel_quantity_litres=litres, amount_paid=amount, fuel_station=provider, odometer_reading=odometer, actual_operator=driver_1, additional_operator=driver_2, recorded_by=user, remarks=f"Imported from Vans Dispatch Maintenance row {source_row}."))
            else:
                description = str(row.get("description") or "Other workshop activity").strip()
                amount = _number(row.get("amount_paid")) if row.get("amount_paid") not in (None, "") else Decimal("0.00")
                key = (vehicle.registration_number.casefold(), service_date, amount, description)
                existing_maintenance = vehicle.pk and MaintenanceRecord.objects.filter(
                    vehicle=vehicle,
                    date_sent_to_garage=service_date,
                    amount_spent=amount,
                    nature_of_repair=description,
                ).exists()
                if key in seen_maintenance_keys or existing_maintenance:
                    raise ValueError("This workshop record already exists or is repeated in the workbook.")
                seen_maintenance_keys.add(key)
                staged_records.append(MaintenanceRecord(vehicle=vehicle, service_type=MaintenanceRecord.ServiceType.OTHER, date_sent_to_garage=service_date, date_returned=service_date, mileage_before_repair=previous_odometer, mileage_after_repair=odometer, actual_operator=driver_1, additional_operator=driver_2, amount_spent=amount, nature_of_repair=description, garage_service_provider=provider, recorded_by=user, remarks=f"Imported from Vans Dispatch Maintenance row {source_row}."))
        except (ValueError, TypeError, ValidationError) as exc:
            errors.append(f"Maintenance row {source_row}: {exc}")

    for record in staged_records:
        try:
            record.full_clean(exclude=["vehicle", "actual_operator", "additional_operator", "recorded_by"])
        except ValidationError as exc:
            errors.append(f"Staged record validation: {exc}")

    if errors:
        return total_rows, 0, errors
    if not commit:
        return total_rows, total_rows, []

    try:
        with transaction.atomic():
            for staff in new_staff:
                staff.save()
                record_change(user=user, action="create", instance=staff, reason="Created from Vans Dispatch workbook")
            for vehicle in new_vehicles:
                if vehicle.assigned_driver:
                    vehicle.assigned_driver = vehicle.assigned_driver
                vehicle.full_clean()
                vehicle.save()
                if vehicle.assigned_driver_id:
                    VehicleAssignment.objects.create(vehicle=vehicle, staff_member=vehicle.assigned_driver, start_date=vehicle.date_added, recorded_by=user, notes="Created from Vans Dispatch workbook")
                record_change(user=user, action="create", instance=vehicle, reason="Created from Vans Dispatch workbook")
            for record in staged_records:
                record.recorded_by = user
                if record.vehicle:
                    record.vehicle = record.vehicle
                if record.actual_operator:
                    record.actual_operator = record.actual_operator
                if hasattr(record, "additional_operator") and record.additional_operator:
                    record.additional_operator = record.additional_operator
                record.full_clean()
                record.save()
                record_change(user=user, action="import", instance=record, reason="Imported from Vans Dispatch workbook")
    except Exception as exc:
        return total_rows, 0, [f"The Vans Dispatch workbook could not be saved: {exc}"]
    return total_rows, total_rows, []
