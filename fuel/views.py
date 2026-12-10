from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from audit.services import record_change, snapshot
from fleetops.permissions import ADMIN_GROUPS, EDIT_GROUPS, role_required
from .analytics import update_fuel_anomalies

from .forms import FuelTransactionForm
from .models import FuelTransaction


@login_required
@role_required(ADMIN_GROUPS)
def fuel_list(request):
    transactions = FuelTransaction.objects.select_related("vehicle", "actual_operator", "additional_operator")
    refuelling_date = request.GET.get("date", "")
    if refuelling_date:
        transactions = transactions.filter(refuelling_date=refuelling_date)
    return render(request, "fuel/list.html", {"transactions": transactions, "refuelling_date": refuelling_date})


@login_required
@role_required(EDIT_GROUPS)
def fuel_create(request):
    form = FuelTransactionForm(request.POST or None)
    if form.is_valid():
        transaction = form.save(commit=False)
        transaction.recorded_by = request.user
        transaction.save()
        update_fuel_anomalies(transaction.vehicle, request.user)
        record_change(user=request.user, action="create", instance=transaction)
        messages.success(request, "Fuel transaction saved.")
        return redirect("fuel:create")
    return render(request, "fuel/form.html", {"form": form, "title": "Record fuel purchase"})


@login_required
@role_required(ADMIN_GROUPS)
def fuel_update(request, pk):
    transaction = get_object_or_404(FuelTransaction, pk=pk)
    previous = snapshot(transaction)
    form = FuelTransactionForm(request.POST or None, instance=transaction)
    if form.is_valid():
        transaction = form.save(commit=False)
        transaction.recorded_by = request.user
        transaction.save()
        update_fuel_anomalies(transaction.vehicle, request.user)
        record_change(user=request.user, action="update", instance=transaction, previous=previous)
        messages.success(request, "Fuel transaction updated.")
        return redirect("fuel:list")
    return render(request, "fuel/form.html", {"form": form, "title": "Update fuel purchase"})
