from collections import defaultdict
from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from audit.alerts import make_fingerprint
from audit.models import OperationalAlert
from deliveries.models import DispatchInvoice
from fuel.models import FuelTransaction
from imports.models import ImportBatch
from maintenance.models import MaintenanceRecord
from mileage.models import MileageRecord
from vehicles.models import Vehicle

from vehicles.services import upcoming_items


QUEUE_KIND = "operations_queue"


def _queue_candidates(user):
    today = timezone.localdate()
    candidates = []

    for item in upcoming_items(today=today):
        if item["status"] not in {"overdue", "soon", "missing_baseline"}:
            continue
        target = "vehicles:schedules" if item["item_type"] == "service" else "vehicles:compliance"
        candidates.append({
            "key": f"due:{item['item_type']}:{item['object_id']}",
            "severity": OperationalAlert.Severity.DANGER if item["status"] == "overdue" else OperationalAlert.Severity.WARNING,
            "title": f"{item['type_label']} {item['status'].replace('_', ' ')}",
            "message": f"{item['type_label']} for {item['subject']} needs review.",
            "vehicle": item.get("vehicle"),
            "staff_member": item.get("staff_member"),
            "url": reverse(target),
            "action_label": "Review",
            "category": "Service and compliance",
        })

    sessions_by_day = defaultdict(set)
    week_ago = today - timedelta(days=7)
    mileage_rows = MileageRecord.objects.filter(
        recording_date__gte=week_ago,
        recording_date__lte=today,
        vehicle__status=Vehicle.Status.ACTIVE,
    ).values_list("vehicle_id", "recording_date", "session")
    for vehicle_id, recording_date, session in mileage_rows:
        sessions_by_day[(vehicle_id, recording_date)].add(session)
    vehicles = Vehicle.objects.in_bulk({vehicle_id for vehicle_id, _ in sessions_by_day})
    for (vehicle_id, recording_date), sessions in sessions_by_day.items():
        if sessions == {MileageRecord.Session.MORNING, MileageRecord.Session.EVENING}:
            distance = MileageRecord.daily_distance(vehicles.get(vehicle_id), recording_date) if vehicle_id in vehicles else None
            if distance is not None and distance < 0:
                vehicle = vehicles[vehicle_id]
                candidates.append({
                    "key": f"mileage-negative:{vehicle_id}:{recording_date.isoformat()}",
                    "severity": OperationalAlert.Severity.DANGER,
                    "title": "Inconsistent odometer readings",
                    "message": f"{vehicle.registration_number} has a negative daily distance ({distance} km) on {recording_date:%d %b %Y}.",
                    "vehicle": vehicle,
                    "url": reverse("mileage:list"),
                    "action_label": "Review readings",
                    "category": "Mileage",
                })
            continue
        vehicle = vehicles.get(vehicle_id)
        if not vehicle:
            continue
        missing = "evening" if MileageRecord.Session.MORNING in sessions else "morning"
        candidates.append({
            "key": f"mileage:{vehicle_id}:{recording_date.isoformat()}",
            "severity": OperationalAlert.Severity.WARNING,
            "title": "Incomplete mileage",
            "message": f"{vehicle.registration_number} is missing its {missing} reading for {recording_date:%d %b %Y}.",
            "vehicle": vehicle,
            "url": reverse("mileage:create"),
            "action_label": "Record mileage",
            "category": "Mileage",
        })

    for record in MileageRecord.objects.filter(
        recording_date__gte=week_ago,
        recording_date__lte=today,
        reading_status=MileageRecord.ReadingStatus.PENDING,
    ).select_related("vehicle"):
        candidates.append({
            "key": f"mileage-pending:{record.pk}",
            "severity": OperationalAlert.Severity.WARNING,
            "title": "Mileage awaiting verification",
            "message": f"{record.vehicle.registration_number} {record.get_session_display().lower()} reading on {record.recording_date:%d %b %Y} needs verification.",
            "vehicle": record.vehicle,
            "url": reverse("mileage:update", args=[record.pk]),
            "action_label": "Verify reading",
            "category": "Mileage",
        })

    for record in MaintenanceRecord.objects.filter(date_returned__isnull=True).select_related("vehicle"):
        candidates.append({
            "key": f"maintenance:{record.pk}",
            "severity": OperationalAlert.Severity.DANGER,
            "title": "Vehicle still at garage",
            "message": f"{record.vehicle.registration_number} has been at {record.garage_service_provider or 'the garage'} since {record.date_sent_to_garage:%d %b %Y} ({record.duration_days} days).",
            "vehicle": record.vehicle,
            "url": reverse("maintenance:update", args=[record.pk]),
            "action_label": "Update record",
            "category": "Maintenance",
        })

    for invoice in DispatchInvoice.objects.filter(status=DispatchInvoice.Status.PENDING).select_related("vehicle"):
        invoice_url = reverse("admin:deliveries_dispatchinvoice_changelist") if user.is_staff else ""
        candidates.append({
            "key": f"dispatch:{invoice.pk}",
            "severity": OperationalAlert.Severity.WARNING,
            "title": "Dispatch invoice pending",
            "message": f"Invoice {invoice.invoice_number} for {invoice.customer} on {invoice.vehicle.registration_number} is awaiting delivery.",
            "vehicle": invoice.vehicle,
            "url": invoice_url,
            "action_label": "Review invoice",
            "category": "Dispatch",
        })

    month_ago = timezone.now() - timedelta(days=30)
    for batch in ImportBatch.objects.filter(status=ImportBatch.Status.FAILED, created_at__gte=month_ago):
        candidates.append({
            "key": f"import:{batch.pk}",
            "severity": OperationalAlert.Severity.WARNING,
            "title": "Import needs correction",
            "message": f"{batch.import_type.title()} upload on {timezone.localtime(batch.created_at):%d %b %Y} has {len(batch.errors)} validation error(s).",
            "url": reverse("imports:history"),
            "action_label": "Review import",
            "category": "Imports",
        })

    for record in FuelTransaction.objects.filter(is_anomalous=True).select_related("vehicle"):
        candidates.append({
            "key": f"fuel:{record.pk}",
            "severity": OperationalAlert.Severity.WARNING,
            "title": "Fuel record flagged",
            "message": f"{record.vehicle.registration_number} fuel record on {record.refuelling_date:%d %b %Y}: {record.anomaly_reason}",
            "vehicle": record.vehicle,
            "url": reverse("fuel:update", args=[record.pk]),
            "action_label": "Review fuel record",
            "category": "Fuel",
        })

    return candidates


def sync_operations_queue(user):
    candidates = _queue_candidates(user)
    existing = {alert.fingerprint: alert for alert in OperationalAlert.objects.filter(kind=QUEUE_KIND)}

    for item in candidates:
        fingerprint = make_fingerprint(QUEUE_KIND, item["key"])
        alert = existing.pop(fingerprint, None)
        metadata = {
            "category": item["category"],
            "action_url": item["url"],
            "action_label": item["action_label"],
            "source_active": True,
        }
        if alert is None:
            OperationalAlert.objects.create(
                fingerprint=fingerprint,
                kind=QUEUE_KIND,
                severity=item["severity"],
                title=item["title"],
                message=item["message"],
                vehicle=item.get("vehicle"),
                staff_member=item.get("staff_member"),
                metadata=metadata,
            )
            continue

        was_inactive = not alert.metadata.get("source_active", True)
        alert.severity = item["severity"]
        alert.title = item["title"]
        alert.message = item["message"]
        alert.vehicle = item.get("vehicle")
        alert.staff_member = item.get("staff_member")
        alert.metadata = metadata
        if was_inactive:
            alert.resolved = False
        alert.save(update_fields=["severity", "title", "message", "vehicle", "staff_member", "metadata", "resolved", "last_seen"])

    for alert in existing.values():
        if alert.metadata.get("source_active", True):
            alert.resolved = True
            alert.metadata = {**alert.metadata, "source_active": False}
            alert.save(update_fields=["resolved", "metadata", "last_seen"])

    return OperationalAlert.objects.filter(kind=QUEUE_KIND, resolved=False).order_by("severity", "last_seen")
