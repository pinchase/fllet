from datetime import date, timedelta

from django.db.models import Q
from django.utils import timezone

from audit.alerts import upsert_alert
from audit.models import OperationalAlert, SystemConfiguration
from fuel.models import FuelTransaction
from mileage.models import MileageRecord

from .models import ComplianceDocument, ServiceSchedule, Vehicle


def latest_vehicle_odometer(vehicle, as_of=None):
    as_of = as_of or timezone.localdate()
    mileage = MileageRecord.objects.filter(vehicle=vehicle, recording_date__lte=as_of, odometer_reading__isnull=False).order_by("-recording_date", "-id").first()
    fuel = FuelTransaction.objects.filter(vehicle=vehicle, refuelling_date__lte=as_of, odometer_reading__isnull=False).order_by("-refuelling_date", "-id").first()
    candidates = []
    if mileage:
        candidates.append((mileage.recording_date, mileage.odometer_reading))
    if fuel:
        candidates.append((fuel.refuelling_date, fuel.odometer_reading))
    return max(candidates, default=(None, None))[1]


def _service_item(schedule, today, configuration):
    current_odometer = latest_vehicle_odometer(schedule.vehicle, today)
    missing_date_baseline = bool(schedule.interval_days and schedule.last_service_date is None)
    missing_odometer_baseline = bool(schedule.interval_kilometres and schedule.last_service_odometer is None)
    if missing_date_baseline or missing_odometer_baseline:
        return {
            "item_type": "service",
            "object_id": schedule.pk,
            "vehicle": schedule.vehicle,
            "subject": schedule.vehicle.registration_number,
            "type_label": "Service baseline",
            "due_date": None,
            "due_odometer": schedule.next_due_odometer,
            "current_odometer": current_odometer,
            "status": "missing_baseline",
            "urgency": 0,
        }
    date_overdue = schedule.next_due_date and schedule.next_due_date < today
    date_soon = schedule.next_due_date and schedule.next_due_date <= today + timedelta(days=configuration.due_window_days)
    km_overdue = schedule.next_due_odometer and current_odometer is not None and current_odometer >= schedule.next_due_odometer
    km_soon = schedule.next_due_odometer and current_odometer is not None and current_odometer >= schedule.next_due_odometer - configuration.due_window_kilometres
    status = "overdue" if date_overdue or km_overdue else "soon" if date_soon or km_soon else "scheduled"
    overdue_days = (today - schedule.next_due_date).days if date_overdue else 0
    overdue_km = (current_odometer - schedule.next_due_odometer) if km_overdue else 0
    return {
        "item_type": "service",
        "object_id": schedule.pk,
        "vehicle": schedule.vehicle,
        "subject": schedule.vehicle.registration_number,
        "type_label": "Vehicle service",
        "due_date": schedule.next_due_date,
        "due_odometer": schedule.next_due_odometer,
        "current_odometer": current_odometer,
        "status": status,
        "urgency": 0 if status == "overdue" else 1 if status == "missing_baseline" else 2,
        "overdue_days": overdue_days,
        "overdue_km": overdue_km,
    }


def _compliance_item(document, today, configuration):
    status = "overdue" if document.expiry_date < today else "soon" if document.expiry_date <= today + timedelta(days=configuration.due_window_days) else "valid"
    return {
        "item_type": "compliance",
        "object_id": document.pk,
        "vehicle": document.vehicle,
        "staff_member": document.staff_member,
        "subject": document.vehicle.registration_number if document.vehicle else document.staff_member.full_name,
        "type_label": document.get_document_type_display(),
        "due_date": document.expiry_date,
        "due_odometer": None,
        "current_odometer": None,
        "status": status,
        "urgency": 0 if status == "overdue" else 1 if status == "soon" else 2,
        "overdue_days": max((today - document.expiry_date).days, 0),
        "overdue_km": 0,
    }


def upcoming_items(*, vehicle_id=None, item_type=None, today=None):
    today = today or timezone.localdate()
    configuration = SystemConfiguration.get_solo()
    items = []
    schedules = ServiceSchedule.objects.select_related("vehicle").all()
    documents = ComplianceDocument.objects.select_related("vehicle", "staff_member").all()
    if vehicle_id:
        schedules = schedules.filter(vehicle_id=vehicle_id)
        documents = documents.filter(Q(vehicle_id=vehicle_id) | Q(staff_member__assigned_vehicles__id=vehicle_id)).distinct()
    if item_type in (None, "service"):
        items.extend(item for item in (_service_item(schedule, today, configuration) for schedule in schedules) if item["status"] != "scheduled")
    if item_type in (None, "compliance"):
        items.extend(item for item in (_compliance_item(document, today, configuration) for document in documents) if item["status"] != "valid")
    return sorted(items, key=lambda item: (item["urgency"], item["due_date"] or date.max, item["subject"], item["type_label"]))


def generate_due_alerts(*, today=None):
    items = upcoming_items(today=today)
    fingerprints = []
    alerts = []
    for item in items:
        identifier = f"{item['item_type']}:{item['object_id']}"
        kind = f"{item['item_type']}_due"
        severity = OperationalAlert.Severity.DANGER if item["status"] == "overdue" else OperationalAlert.Severity.WARNING
        title = f"{item['type_label']} {item['status'].replace('_', ' ')}"
        due_text = item["due_date"] or (f"odometer {item['due_odometer']} km" if item["due_odometer"] else "baseline")
        message = f"{item['type_label']} for {item['subject']} is {item['status'].replace('_', ' ')}; due {due_text}."
        alert = upsert_alert(kind=kind, identifier=identifier, severity=severity, title=title, message=message, vehicle=item.get("vehicle"), staff_member=item.get("staff_member"), metadata={"status": item["status"], "due_date": str(item["due_date"]) if item["due_date"] else None, "due_odometer": item["due_odometer"]})
        fingerprints.append(alert.fingerprint)
        alerts.append({"level": severity, "title": title, "message": message})
    OperationalAlert.objects.filter(kind__in=["service_due", "compliance_due"], resolved=False).exclude(fingerprint__in=fingerprints).update(resolved=True)
    return alerts
