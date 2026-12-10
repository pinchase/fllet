from django.contrib import messages
from django.contrib.auth.decorators import login_required
from datetime import timedelta
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from audit.services import record_change, snapshot
from fleetops.permissions import ADMIN_GROUPS, EDIT_GROUPS, role_required

from .forms import ComplianceDocumentForm, ServiceScheduleForm, VehicleForm
from .models import ComplianceDocument, ServiceSchedule, Vehicle, VehicleAssignment


@login_required
@role_required(ADMIN_GROUPS)
def vehicle_list(request):
    query = request.GET.get("q", "").strip()
    status = request.GET.get("status", "")
    vehicles = Vehicle.objects.select_related("assigned_driver")
    if query:
        vehicles = vehicles.filter(Q(registration_number__icontains=query) | Q(chassis_number__icontains=query) | Q(assigned_driver__full_name__icontains=query))
    if status:
        vehicles = vehicles.filter(status=status)
    return render(request, "vehicles/list.html", {"vehicles": vehicles, "query": query, "status": status, "status_choices": Vehicle.Status.choices})


@login_required
@role_required(EDIT_GROUPS)
def vehicle_create(request):
    form = VehicleForm(request.POST or None)
    if form.is_valid():
        vehicle = form.save()
        if vehicle.assigned_driver:
            VehicleAssignment.objects.create(vehicle=vehicle, staff_member=vehicle.assigned_driver, start_date=vehicle.date_added, recorded_by=request.user)
        record_change(user=request.user, action="create", instance=vehicle)
        messages.success(request, "Vehicle registered.")
        return redirect("vehicles:create")
    return render(request, "vehicles/form.html", {"form": form, "title": "Register vehicle"})


@login_required
@role_required(ADMIN_GROUPS)
def vehicle_update(request, pk):
    vehicle = get_object_or_404(Vehicle, pk=pk)
    previous = snapshot(vehicle)
    previous_driver_id = vehicle.assigned_driver_id
    form = VehicleForm(request.POST or None, instance=vehicle)
    if form.is_valid():
        with transaction.atomic():
            vehicle = form.save()
            if previous_driver_id != vehicle.assigned_driver_id and vehicle.assigned_driver:
                today = timezone.localdate()
                VehicleAssignment.objects.filter(vehicle=vehicle, end_date__isnull=True).update(end_date=today - timedelta(days=1))
                VehicleAssignment.objects.create(vehicle=vehicle, staff_member=vehicle.assigned_driver, start_date=today, recorded_by=request.user)
        record_change(user=request.user, action="update", instance=vehicle, previous=previous, reason="Vehicle details or assignment changed")
        messages.success(request, "Vehicle updated.")
        return redirect("vehicles:list")
    return render(request, "vehicles/form.html", {"form": form, "title": "Update vehicle"})


@login_required
@role_required(ADMIN_GROUPS)
def schedule_list(request):
    schedules = ServiceSchedule.objects.select_related("vehicle").all()
    return render(request, "vehicles/schedule_list.html", {"schedules": schedules})


@login_required
@role_required(EDIT_GROUPS)
def schedule_create(request):
    form = ServiceScheduleForm(request.POST or None)
    if form.is_valid():
        schedule = form.save(commit=False)
        schedule.recorded_by = request.user
        schedule.save()
        record_change(user=request.user, action="create", instance=schedule)
        messages.success(request, "Service schedule saved.")
        return redirect("vehicles:schedule-create")
    return render(request, "vehicles/schedule_form.html", {"form": form, "title": "Add service schedule"})


@login_required
@role_required(ADMIN_GROUPS)
def schedule_update(request, pk):
    schedule = get_object_or_404(ServiceSchedule, pk=pk)
    previous = snapshot(schedule)
    form = ServiceScheduleForm(request.POST or None, instance=schedule)
    if form.is_valid():
        schedule = form.save(commit=False)
        schedule.recorded_by = request.user
        schedule.save()
        record_change(user=request.user, action="update", instance=schedule, previous=previous, reason="Service schedule changed")
        messages.success(request, "Service schedule updated.")
        return redirect("vehicles:schedules")
    return render(request, "vehicles/schedule_form.html", {"form": form, "title": "Update service schedule"})


@login_required
@role_required(ADMIN_GROUPS)
def compliance_list(request):
    documents = ComplianceDocument.objects.select_related("vehicle", "staff_member").all()
    document_type = request.GET.get("type", "")
    vehicle_id = request.GET.get("vehicle", "")
    if document_type:
        documents = documents.filter(document_type=document_type)
    if vehicle_id:
        documents = documents.filter(vehicle_id=vehicle_id)
    return render(request, "vehicles/compliance_list.html", {"documents": documents, "document_type": document_type, "vehicle_id": vehicle_id, "document_types": ComplianceDocument.DocumentType.choices, "vehicles": Vehicle.objects.all()})


@login_required
@role_required(EDIT_GROUPS)
def compliance_create(request):
    form = ComplianceDocumentForm(request.POST or None, request.FILES or None)
    if form.is_valid():
        document = form.save(commit=False)
        document.recorded_by = request.user
        document.save()
        record_change(user=request.user, action="create", instance=document)
        messages.success(request, "Compliance document saved.")
        return redirect("vehicles:compliance-create")
    return render(request, "vehicles/compliance_form.html", {"form": form, "title": "Add compliance document"})


@login_required
@role_required(ADMIN_GROUPS)
def compliance_update(request, pk):
    document = get_object_or_404(ComplianceDocument, pk=pk)
    previous = snapshot(document)
    form = ComplianceDocumentForm(request.POST or None, request.FILES or None, instance=document)
    if form.is_valid():
        document = form.save(commit=False)
        document.recorded_by = request.user
        document.save()
        record_change(user=request.user, action="update", instance=document, previous=previous, reason="Compliance document changed")
        messages.success(request, "Compliance document updated.")
        return redirect("vehicles:compliance")
    return render(request, "vehicles/compliance_form.html", {"form": form, "title": "Update compliance document"})
