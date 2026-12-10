from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from audit.services import record_change, snapshot
from fleetops.permissions import ADMIN_GROUPS, EDIT_GROUPS, role_required
from vehicles.models import Vehicle

from .forms import MaintenanceRecordForm
from .models import MaintenanceRecord


@login_required
@role_required(ADMIN_GROUPS)
def maintenance_list(request):
    records = MaintenanceRecord.objects.select_related("vehicle", "actual_operator", "additional_operator")
    status = request.GET.get("status", "")
    if status == "open":
        records = records.filter(date_returned__isnull=True)
    elif status == "closed":
        records = records.filter(date_returned__isnull=False)
    return render(request, "maintenance/list.html", {"records": records, "status": status})


@login_required
@role_required(EDIT_GROUPS)
def maintenance_create(request):
    form = MaintenanceRecordForm(request.POST or None)
    if form.is_valid():
        record = form.save(commit=False)
        record.recorded_by = request.user
        record.save()
        if record.is_open:
            Vehicle.objects.filter(pk=record.vehicle_id).update(status=Vehicle.Status.MAINTENANCE)
        record_change(user=request.user, action="create", instance=record)
        messages.success(request, "Maintenance record saved.")
        return redirect("maintenance:create")
    return render(request, "maintenance/form.html", {"form": form, "title": "Record maintenance"})


@login_required
@role_required(ADMIN_GROUPS)
def maintenance_update(request, pk):
    record = get_object_or_404(MaintenanceRecord, pk=pk)
    previous = snapshot(record)
    form = MaintenanceRecordForm(request.POST or None, instance=record)
    if form.is_valid():
        record = form.save(commit=False)
        record.recorded_by = request.user
        record.save()
        if record.is_open:
            Vehicle.objects.filter(pk=record.vehicle_id).update(status=Vehicle.Status.MAINTENANCE)
        elif not MaintenanceRecord.objects.filter(vehicle_id=record.vehicle_id, date_returned__isnull=True).exclude(pk=record.pk).exists():
            Vehicle.objects.filter(pk=record.vehicle_id, status=Vehicle.Status.MAINTENANCE).update(status=Vehicle.Status.ACTIVE)
        record_change(user=request.user, action="update", instance=record, previous=previous)
        messages.success(request, "Maintenance record updated.")
        return redirect("maintenance:list")
    return render(request, "maintenance/form.html", {"form": form, "title": "Update maintenance"})
