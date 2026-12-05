from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError
from django.shortcuts import get_object_or_404, redirect, render

from audit.services import record_change, snapshot
from fleetops.permissions import ADMIN_GROUPS, EDIT_GROUPS, role_required

from .forms import DeliveryRecordForm
from .models import DeliveryRecord


@login_required
@role_required(ADMIN_GROUPS)
def delivery_list(request):
    records = DeliveryRecord.objects.select_related("vehicle", "actual_driver")
    delivery_date = request.GET.get("date", "")
    if delivery_date:
        records = records.filter(delivery_date=delivery_date)
    return render(request, "deliveries/list.html", {"records": records, "delivery_date": delivery_date})


@login_required
@role_required(EDIT_GROUPS)
def delivery_create(request):
    form = DeliveryRecordForm(request.POST or None)
    if form.is_valid():
        try:
            record = form.save(commit=False)
            record.recorded_by = request.user
            record.save()
        except IntegrityError:
            form.add_error(None, "A delivery submission already exists for this vehicle and date.")
        else:
            record_change(user=request.user, action="create", instance=record)
            messages.success(request, "Delivery record saved.")
            return redirect("deliveries:create")
    return render(request, "deliveries/form.html", {"form": form, "title": "Record daily deliveries"})


@login_required
@role_required(ADMIN_GROUPS)
def delivery_update(request, pk):
    record = get_object_or_404(DeliveryRecord, pk=pk)
    previous = snapshot(record)
    form = DeliveryRecordForm(request.POST or None, instance=record)
    if form.is_valid():
        record = form.save(commit=False)
        record.recorded_by = request.user
        record.save()
        record_change(user=request.user, action="update", instance=record, previous=previous)
        messages.success(request, "Delivery record updated.")
        return redirect("deliveries:list")
    return render(request, "deliveries/form.html", {"form": form, "title": "Update delivery record"})
