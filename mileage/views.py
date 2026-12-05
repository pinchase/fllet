from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError
from django.shortcuts import get_object_or_404, redirect, render

from audit.services import record_change, snapshot
from fleetops.permissions import ADMIN_GROUPS, EDIT_GROUPS, role_required
from vehicles.models import Vehicle

from .forms import MileageRecordForm
from .models import MileageRecord


@login_required
@role_required(ADMIN_GROUPS)
def mileage_list(request):
    records = MileageRecord.objects.select_related("vehicle", "actual_operator")
    recording_date = request.GET.get("date", "")
    if recording_date:
        records = records.filter(recording_date=recording_date)
    return render(request, "mileage/list.html", {"records": records, "recording_date": recording_date, "vehicles": Vehicle.objects.all()})


@login_required
@role_required(EDIT_GROUPS)
def mileage_create(request):
    form = MileageRecordForm(request.POST or None)
    if form.is_valid():
        try:
            record = form.save(commit=False)
            record.recorded_by = request.user
            record.save()
        except IntegrityError:
            form.add_error(None, "A record already exists for this vehicle, date and session.")
        else:
            record_change(user=request.user, action="create", instance=record)
            messages.success(request, "Mileage record saved.")
            return redirect("mileage:create")
    return render(request, "mileage/form.html", {"form": form, "title": "Record movement"})


@login_required
@role_required(ADMIN_GROUPS)
def mileage_update(request, pk):
    record = get_object_or_404(MileageRecord, pk=pk)
    previous = snapshot(record)
    form = MileageRecordForm(request.POST or None, instance=record)
    if form.is_valid():
        record = form.save(commit=False)
        record.recorded_by = request.user
        record.save()
        record_change(user=request.user, action="update", instance=record, previous=previous, reason=record.correction_reason)
        messages.success(request, "Mileage record corrected and audited.")
        return redirect("mileage:list")
    return render(request, "mileage/form.html", {"form": form, "title": "Correct mileage record"})
