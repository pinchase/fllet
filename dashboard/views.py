from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from audit.models import OperationalAlert, SystemConfiguration
from audit.services import record_change, snapshot
from .services import build_dashboard, management_alerts, selected_period
from vehicles.models import Vehicle
from vehicles.services import generate_due_alerts, upcoming_items
from fleetops.permissions import ADMIN_GROUPS, role_required
from .operations import QUEUE_KIND, sync_operations_queue


def home(request):
    return render(request, "home.html")


@login_required
@role_required(ADMIN_GROUPS)
def dashboard(request):
    start, end, period_label = selected_period(request.GET)
    data = build_dashboard(start, end)
    alerts = generate_due_alerts() + management_alerts(data)
    return render(request, "dashboard/index.html", {"data": data, "alerts": alerts, "start": start, "end": end, "period_label": period_label, "chart_data": data["trend"]})


@login_required
@role_required(ADMIN_GROUPS)
def upcoming(request):
    vehicle_id = request.GET.get("vehicle") or None
    item_type = request.GET.get("type") or None
    generate_due_alerts()
    configuration = SystemConfiguration.get_solo()
    return render(request, "dashboard/upcoming.html", {"items": upcoming_items(vehicle_id=vehicle_id, item_type=item_type), "vehicles": Vehicle.objects.all(), "vehicle_id": vehicle_id or "", "item_type": item_type or "", "configuration": configuration})


@login_required
@role_required(ADMIN_GROUPS)
def operations_queue(request):
    sync_operations_queue(request.user)
    show_resolved = request.GET.get("status") == "resolved"
    alerts = OperationalAlert.objects.filter(kind=QUEUE_KIND, resolved=show_resolved).select_related("vehicle", "staff_member")
    counts = {
        "open": OperationalAlert.objects.filter(kind=QUEUE_KIND, resolved=False).count(),
        "resolved": OperationalAlert.objects.filter(kind=QUEUE_KIND, resolved=True).count(),
    }
    return render(request, "dashboard/operations_queue.html", {
        "alerts": alerts,
        "counts": counts,
        "show_resolved": show_resolved,
    })


@login_required
@role_required(ADMIN_GROUPS)
@require_POST
def operations_queue_action(request, alert_id):
    alert = get_object_or_404(OperationalAlert, pk=alert_id, kind=QUEUE_KIND)
    action = request.POST.get("action")
    if action == "resolve" and not alert.resolved:
        previous = snapshot(alert)
        alert.resolved = True
        alert.save(update_fields=["resolved", "last_seen"])
        record_change(user=request.user, action="resolve", instance=alert, previous=previous, reason="Resolved from operations queue")
        messages.success(request, f"Resolved: {alert.title}.")
    elif action == "reopen" and alert.resolved and alert.metadata.get("source_active", True):
        previous = snapshot(alert)
        alert.resolved = False
        alert.save(update_fields=["resolved", "last_seen"])
        record_change(user=request.user, action="reopen", instance=alert, previous=previous, reason="Reopened from operations queue")
        messages.success(request, f"Reopened: {alert.title}.")
    else:
        messages.info(request, "That queue action is no longer available.")
    return redirect("operations_queue")
